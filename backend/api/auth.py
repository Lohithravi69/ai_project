from __future__ import annotations

import json
import logging
import os
import secrets
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.database.models import User, UserBiometric, UserPasskey
from backend.database.session import get_session
from backend.models.schemas import (
    ApiKeyCreateRequest,
    ApiKeyResponse,
    AuthResponse,
    BiometricEnrollRequest,
    BiometricRead,
    BiometricStatusResponse,
    BiometricVerifyRequest,
    LoginRequest,
    MasterPasskeyLoginRequest,
    MasterPasskeySetRequest,
    PasskeyAuthOptionsResponse,
    PasskeyAuthVerifyRequest,
    PasskeyCredentialRead,
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationOptionsResponse,
    PasskeyRegistrationVerifyRequest,
    PasskeyStatusResponse,
    RegisterRequest,
    TokenRefreshRequest,
    UserRead,
)
from backend.security.biometrics import (
    generate_biometric_salt,
    hash_biometric_template,
    verify_live_biometric,
)
from backend.security.deps import ROLE_ADMIN, ROLE_DEVELOPER, CurrentUser, hash_api_key, require_roles
from backend.security.passkeys import (
    b64url_decode,
    b64url_encode,
    challenge_store,
    create_passkey_auth_options,
    create_passkey_registration_options,
    verify_passkey_auth,
    verify_passkey_registration,
)
from backend.security.passwords import hash_password, verify_password
from backend.security.tokens import create_access_token, create_refresh_token, decode_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])

DEFAULT_OWNER = os.getenv("OWNER_USERNAME", "lohith")


def _user_read(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


async def _auth_response(user: User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id, user.role),
        user=_user_read(user),
    )


async def _get_or_create_owner(session: AsyncSession) -> User:
    """Ensure the personal owner user account exists for single-owner personal use."""
    result = await session.execute(select(User).order_by(User.created_at))
    user = result.scalars().first()
    if user is not None:
        return user

    initial_pw = secrets.token_urlsafe(24)
    user = User(
        username=DEFAULT_OWNER,
        password_hash=hash_password(initial_pw),
        role=ROLE_ADMIN,
        is_active=True,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def _get_owner_passkeys(owner_id: str, session: AsyncSession) -> list[UserPasskey]:
    result = await session.execute(
        select(UserPasskey).where(UserPasskey.user_id == owner_id).order_by(UserPasskey.created_at.desc())
    )
    return list(result.scalars().all())


async def _get_owner_biometrics(owner_id: str, session: AsyncSession) -> list[UserBiometric]:
    result = await session.execute(
        select(UserBiometric).where(UserBiometric.user_id == owner_id).order_by(UserBiometric.created_at.desc())
    )
    return list(result.scalars().all())


# ── Traditional Endpoints ───────────────────────────────────────────────────


@router.post("/register", response_model=AuthResponse)
async def register(payload: RegisterRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    """Bootstrap a first user. Disabled once a user already exists."""
    count_result = await session.execute(select(func.count()).select_from(User))
    if count_result.scalar_one() > 0:
        raise HTTPException(status_code=403, detail="Registration is disabled. Personal owner mode is active.")

    existing = await session.execute(select(User).where(User.username == payload.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="Username already taken")

    user = User(username=payload.username, password_hash=hash_password(payload.password), role=ROLE_ADMIN)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return await _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    result = await session.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User is deactivated")

    user.last_login_at = func.now()
    await session.commit()
    await session.refresh(user)
    return await _auth_response(user)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(payload: TokenRefreshRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    data = decode_token(payload.refresh_token)
    if data is None or data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    result = await session.execute(select(User).where(User.id == data["sub"]))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    return await _auth_response(user)


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser):
    return _user_read(current_user)


@router.get("/users", response_model=list[UserRead])
async def list_users(
    current_user: Annotated[User, Depends(require_roles(ROLE_ADMIN))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    result = await session.execute(select(User).order_by(User.username))
    return [_user_read(u) for u in result.scalars().all()]


# ── Passkey & Windows Biometrics Endpoints ──────────────────────────────────


@router.get("/passkey/status", response_model=PasskeyStatusResponse)
async def passkey_status(session: Annotated[AsyncSession, Depends(get_session)]):
    """Retrieve owner and passkey status for the personal workspace."""
    owner = await _get_or_create_owner(session)
    passkeys = await _get_owner_passkeys(owner.id, session)
    return PasskeyStatusResponse(
        has_owner=True,
        has_passkeys=len(passkeys) > 0,
        has_master_passkey=bool(owner.master_passkey_hash),
        owner_username=owner.username,
        passkeys_count=len(passkeys),
    )


@router.post("/passkey/register/options", response_model=PasskeyRegistrationOptionsResponse)
async def passkey_register_options(
    payload: PasskeyRegistrationOptionsRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Generate WebAuthn creation options for Windows Hello / Passkey enrollment."""
    owner = await _get_or_create_owner(session)
    passkeys = await _get_owner_passkeys(owner.id, session)
    existing_creds = [{"credential_id": p.credential_id} for p in passkeys]

    options_dict, challenge = create_passkey_registration_options(
        user_id=owner.id,
        user_name=owner.username,
        user_display_name=f"{owner.username} (Personal Owner)",
        existing_credentials=existing_creds,
    )

    session_id = str(uuid4())
    challenge_store.set(session_id, challenge)
    return PasskeyRegistrationOptionsResponse(options=options_dict, session_id=session_id)


@router.post("/passkey/register/verify", response_model=AuthResponse)
async def passkey_register_verify(
    payload: PasskeyRegistrationVerifyRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Verify WebAuthn attestation response, save Passkey credential, and authenticate."""
    expected_challenge = challenge_store.get_and_consume(payload.session_id)
    if not expected_challenge:
        raise HTTPException(status_code=400, detail="Registration session expired or invalid. Please try again.")

    owner = await _get_or_create_owner(session)
    origin = request.headers.get("origin") or "http://localhost:3000"

    try:
        verification = verify_passkey_registration(
            credential_json=json.dumps(payload.credential),
            expected_challenge=expected_challenge,
            origin=origin,
        )
    except Exception as e:
        logger.warning(f"Passkey registration verification failed: {e}")
        raise HTTPException(status_code=400, detail=f"Passkey verification failed: {e}")

    credential_id = b64url_encode(verification.credential_id)
    public_key = b64url_encode(verification.credential_public_key)
    aaguid_str = str(verification.aaguid) if verification.aaguid else None

    # Check if credential already exists
    existing = await session.execute(
        select(UserPasskey).where(UserPasskey.credential_id == credential_id)
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="This passkey / biometric is already enrolled.")

    passkey_entry = UserPasskey(
        user_id=owner.id,
        credential_id=credential_id,
        public_key=public_key,
        sign_count=verification.sign_count,
        device_name=payload.device_name or "Windows Hello / Passkey",
        aaguid=aaguid_str,
        transports=payload.credential.get("response", {}).get("transports", ["internal"]),
        last_used_at=func.now(),
    )
    session.add(passkey_entry)
    owner.last_login_at = func.now()
    await session.commit()
    await session.refresh(owner)
    return await _auth_response(owner)


@router.post("/passkey/authenticate/options", response_model=PasskeyAuthOptionsResponse)
async def passkey_auth_options(session: Annotated[AsyncSession, Depends(get_session)]):
    """Generate WebAuthn assertion options for one-click Windows Hello biometric unlock."""
    owner = await _get_or_create_owner(session)
    passkeys = await _get_owner_passkeys(owner.id, session)
    credentials = [{"credential_id": p.credential_id} for p in passkeys]
    options_dict, challenge = create_passkey_auth_options(credentials=credentials)

    session_id = str(uuid4())
    challenge_store.set(session_id, challenge)
    return PasskeyAuthOptionsResponse(options=options_dict, session_id=session_id)


@router.post("/passkey/authenticate/verify", response_model=AuthResponse)
async def passkey_auth_verify(
    payload: PasskeyAuthVerifyRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Verify WebAuthn assertion signature (Windows Hello), update counter, and grant access."""
    expected_challenge = challenge_store.get_and_consume(payload.session_id)
    if not expected_challenge:
        raise HTTPException(status_code=400, detail="Authentication session expired. Please retry.")

    cred_raw_id = payload.credential.get("id") or payload.credential.get("rawId")
    if not cred_raw_id:
        raise HTTPException(status_code=400, detail="Missing credential identifier.")

    result = await session.execute(
        select(UserPasskey).where(UserPasskey.credential_id == cred_raw_id)
    )
    passkey_entry = result.scalar_one_or_none()
    if passkey_entry is None:
        raise HTTPException(status_code=404, detail="Unrecognized passkey device.")

    user_result = await session.execute(select(User).where(User.id == passkey_entry.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="User account is deactivated.")

    origin = request.headers.get("origin") or "http://localhost:3000"

    try:
        verification = verify_passkey_auth(
            credential_json=json.dumps(payload.credential),
            expected_challenge=expected_challenge,
            credential_public_key=b64url_decode(passkey_entry.public_key),
            credential_current_sign_count=passkey_entry.sign_count,
            origin=origin,
        )
    except Exception as e:
        logger.warning(f"Passkey auth failed: {e}")
        raise HTTPException(status_code=401, detail=f"Biometric verification failed: {e}")

    # Monotonic sign count update
    passkey_entry.sign_count = verification.new_sign_count
    passkey_entry.last_used_at = func.now()
    user.last_login_at = func.now()
    await session.commit()
    await session.refresh(user)
    return await _auth_response(user)


@router.post("/passkey/master-login", response_model=AuthResponse)
async def master_passkey_login(
    payload: MasterPasskeyLoginRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Unlock via personal Master Passkey / PIN fallback."""
    owner = await _get_or_create_owner(session)
    valid = False

    # 1. Check custom master passkey hash if set
    if owner.master_passkey_hash and verify_password(payload.passkey, owner.master_passkey_hash):
        valid = True
    # 2. Check standard password hash
    elif verify_password(payload.passkey, owner.password_hash):
        valid = True
    # 3. Check environment master passkey fallback
    elif os.getenv("MASTER_PASSKEY") and secrets.compare_digest(payload.passkey, os.getenv("MASTER_PASSKEY", "")):
        valid = True

    if not valid:
        raise HTTPException(status_code=401, detail="Invalid Master Passkey / PIN.")

    owner.last_login_at = func.now()
    await session.commit()
    await session.refresh(owner)
    return await _auth_response(owner)


@router.post("/passkey/master-set")
async def master_passkey_set(
    payload: MasterPasskeySetRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Set or update the personal Master Passkey / PIN."""
    current_user.master_passkey_hash = hash_password(payload.passkey)
    await session.commit()
    return {"status": "success", "message": "Master Passkey updated successfully."}


@router.get("/passkey/credentials", response_model=list[PasskeyCredentialRead])
async def list_passkeys(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """List all registered passkeys / biometrics for the owner."""
    result = await session.execute(
        select(UserPasskey).where(UserPasskey.user_id == current_user.id).order_by(UserPasskey.created_at.desc())
    )
    creds = result.scalars().all()
    return [
        PasskeyCredentialRead(
            id=c.id,
            credential_id=c.credential_id,
            device_name=c.device_name,
            created_at=c.created_at,
            last_used_at=c.last_used_at,
        )
        for c in creds
    ]


@router.delete("/passkey/credentials/{credential_id}")
async def delete_passkey(
    credential_id: str,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Revoke an enrolled passkey / biometric."""
    result = await session.execute(
        select(UserPasskey).where(
            UserPasskey.credential_id == credential_id,
            UserPasskey.user_id == current_user.id,
        )
    )
    cred = result.scalar_one_or_none()
    if cred is None:
        raise HTTPException(status_code=404, detail="Passkey not found.")

    await session.delete(cred)
    await session.commit()
    return {"status": "revoked"}


# ── Live Webpage Biometric Scanning Endpoints ───────────────────────────────


@router.get("/biometrics/status", response_model=BiometricStatusResponse)
async def biometric_status(session: Annotated[AsyncSession, Depends(get_session)]):
    """Check owner status, enrolled in-webpage biometrics, passkeys, and master PIN."""
    owner = await _get_or_create_owner(session)
    passkeys = await _get_owner_passkeys(owner.id, session)
    biometrics = await _get_owner_biometrics(owner.id, session)
    enrolled_types = sorted(list({b.biometric_type for b in biometrics}))
    return BiometricStatusResponse(
        has_owner=True,
        has_biometrics=len(biometrics) > 0,
        has_passkeys=len(passkeys) > 0,
        has_master_passkey=bool(owner.master_passkey_hash),
        owner_username=owner.username,
        enrolled_types=enrolled_types,
        biometrics_count=len(biometrics),
        passkeys_count=len(passkeys),
    )


@router.post("/biometrics/enroll", response_model=AuthResponse)
async def biometric_enroll(
    payload: BiometricEnrollRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Enroll a live fingerprint or facial biometric signature with salted cryptographic hashing."""
    owner = await _get_or_create_owner(session)
    salt = generate_biometric_salt()
    t_hash = hash_biometric_template(payload.template, salt)

    entry = UserBiometric(
        user_id=owner.id,
        biometric_type=payload.biometric_type,
        template_hash=t_hash,
        salt=salt,
        label=payload.label or f"Owner {payload.biometric_type.capitalize()}",
        confidence_threshold=0.82,
        metadata_json={
            **payload.metadata,
            "ref_template": payload.template if payload.template.startswith("[") else None,
        },
        last_used_at=func.now(),
    )
    session.add(entry)
    owner.last_login_at = func.now()
    await session.commit()
    await session.refresh(owner)
    return await _auth_response(owner)


@router.post("/biometrics/verify", response_model=AuthResponse)
async def biometric_verify(
    payload: BiometricVerifyRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Verify live biometric scan (fingerprint or face) against enrolled template."""
    owner = await _get_or_create_owner(session)
    biometrics = await _get_owner_biometrics(owner.id, session)
    matching_entries = [b for b in biometrics if b.biometric_type == payload.biometric_type] or biometrics

    if not matching_entries:
        raise HTTPException(
            status_code=404,
            detail=f"No enrolled {payload.biometric_type} biometric found. Please enroll first.",
        )

    matched_entry = None
    highest_score = 0.0

    for entry in matching_entries:
        ref = entry.metadata_json.get("ref_template") if isinstance(entry.metadata_json, dict) else None
        is_valid, score = verify_live_biometric(
            incoming_template=payload.template,
            stored_hash=entry.template_hash,
            stored_salt=entry.salt,
            stored_template_ref=ref,
            threshold=entry.confidence_threshold,
        )
        if is_valid and score >= highest_score:
            matched_entry = entry
            highest_score = score

    if not matched_entry:
        raise HTTPException(
            status_code=401,
            detail="Biometric verification failed. Scanned signature did not match enrolled owner profile.",
        )

    matched_entry.last_used_at = func.now()
    owner.last_login_at = func.now()
    await session.commit()
    await session.refresh(owner)
    return await _auth_response(owner)


@router.get("/biometrics/list", response_model=list[BiometricRead])
async def list_biometrics(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """List all enrolled in-webpage biometrics for the owner."""
    biometrics = await _get_owner_biometrics(current_user.id, session)
    return [
        BiometricRead(
            id=b.id,
            biometric_type=b.biometric_type,
            label=b.label,
            confidence_threshold=b.confidence_threshold,
            created_at=b.created_at,
            last_used_at=b.last_used_at,
        )
        for b in biometrics
    ]


@router.delete("/biometrics/{biometric_id}")
async def delete_biometric(
    biometric_id: str,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Revoke an enrolled biometric profile."""
    result = await session.execute(
        select(UserBiometric).where(
            UserBiometric.id == biometric_id,
            UserBiometric.user_id == current_user.id,
        )
    )
    bio = result.scalar_one_or_none()
    if bio is None:
        raise HTTPException(status_code=404, detail="Biometric entry not found.")

    await session.delete(bio)
    await session.commit()
    return {"status": "revoked"}


# ── API Key Endpoints ───────────────────────────────────────────────────────


@router.post("/api-key", response_model=ApiKeyResponse)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    current_user: Annotated[User, Depends(require_roles(ROLE_ADMIN, ROLE_DEVELOPER))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Generate an API key for CLI/automation. Rotates any existing key."""
    plaintext = secrets.token_urlsafe(32)
    current_user.api_key_hash = hash_api_key(plaintext)
    current_user.api_key_name = payload.name
    await session.commit()
    return ApiKeyResponse(api_key=plaintext, name=payload.name)


@router.post("/api-key/revoke")
async def revoke_api_key(
    current_user: Annotated[User, Depends(require_roles(ROLE_ADMIN, ROLE_DEVELOPER))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    current_user.api_key_hash = None
    current_user.api_key_name = None
    await session.commit()
    return {"status": "revoked"}
