from __future__ import annotations

import json
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.models import (
    ApiKeyRecord,
    GitHubConnection,
    RefreshTokenRecord,
    RevokedTokenRecord,
    User,
    UserBiometric,
    UserPasskey,
)
from backend.database.session import get_session
from backend.models.schemas import (
    ApiKeyCreateRequest,
    ApiKeyListItem,
    ApiKeyResponse,
    AuthResponse,
    BiometricEnrollRequest,
    BiometricRead,
    BiometricStatusResponse,
    BiometricVerifyRequest,
    LoginRequest,
    LogoutRequest,
    MasterPasskeyLoginRequest,
    MasterPasskeySetRequest,
    OwnerBootstrapRequest,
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
    encrypt_biometric_vector,
    generate_biometric_salt,
    hash_biometric_template,
    verify_live_biometric,
)
from backend.security.crypto import rotate_secret
from backend.security.deps import (
    ROLE_ADMIN,
    ROLE_DEVELOPER,
    VALID_API_KEY_SCOPES,
    CurrentUser,
    hash_api_key,
    require_roles,
)
from backend.security.passkeys import (
    b64url_decode,
    b64url_encode,
    challenge_store,
    create_passkey_auth_options,
    create_passkey_registration_options,
    verify_passkey_auth,
    verify_passkey_registration,
)
from backend.security.passwords import hash_password, needs_rehash, verify_password
from backend.security.tokens import ACCESS, REFRESH, create_access_token, create_refresh_token, decode_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _user_read(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


async def _issue_session_tokens(
    user: User,
    session: AsyncSession,
    *,
    client_name: str = "web",
    family: str | None = None,
) -> AuthResponse:
    settings = get_settings()
    token_family = family or uuid4().hex
    refresh_jti = uuid4().hex
    access_token = create_access_token(user.id, user.role, token_version=user.token_version)
    refresh_token = create_refresh_token(
        user.id,
        user.role,
        token_version=user.token_version,
        jti=refresh_jti,
        family=token_family,
    )
    session.add(
        RefreshTokenRecord(
            user_id=user.id,
            jti=refresh_jti,
            token_family=token_family,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
            client_name=client_name[:128],
        )
    )
    await session.commit()
    return AuthResponse(access_token=access_token, refresh_token=refresh_token, user=_user_read(user))


async def _find_owner(session: AsyncSession) -> User | None:
    """Look up the primary admin/owner without auto-provisioning on unauthenticated routes."""
    result = await session.execute(
        select(User).where(User.role == ROLE_ADMIN).order_by(User.created_at)
    )
    owner = result.scalars().first()
    if owner is not None:
        return owner
    result = await session.execute(select(User).order_by(User.created_at))
    return result.scalars().first()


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


# ── Traditional & Session Endpoints ─────────────────────────────────────────


@router.post("/register", response_model=AuthResponse)
async def register(payload: RegisterRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    """Bootstrap the first owner account. Disabled once any user exists."""
    count_result = await session.execute(select(func.count()).select_from(User))
    if count_result.scalar_one() > 0:
        raise HTTPException(status_code=403, detail="Registration is disabled. Owner account already exists.")

    existing = await session.execute(select(User).where(User.username == payload.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="Username already taken")

    user = User(username=payload.username, password_hash=hash_password(payload.password), role=ROLE_ADMIN)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return await _issue_session_tokens(user, session)


@router.post("/bootstrap-owner", response_model=AuthResponse)
async def bootstrap_owner(payload: OwnerBootstrapRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    """Explicitly initialize the owner account when zero users exist."""
    settings = get_settings()
    if settings.owner_bootstrap_token:
        if not payload.bootstrap_token or not secrets.compare_digest(payload.bootstrap_token, settings.owner_bootstrap_token):
            raise HTTPException(status_code=403, detail="Invalid owner bootstrap token")

    count_result = await session.execute(select(func.count()).select_from(User))
    if count_result.scalar_one() > 0:
        raise HTTPException(status_code=403, detail="Owner account already initialized")

    user = User(username=payload.username, password_hash=hash_password(payload.password), role=ROLE_ADMIN)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return await _issue_session_tokens(user, session)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    result = await session.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User is deactivated")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    user.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(user)
    return await _issue_session_tokens(user, session)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(payload: TokenRefreshRequest, session: Annotated[AsyncSession, Depends(get_session)]):
    data = decode_token(payload.refresh_token, expected_type=REFRESH)
    if data is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user = (await session.execute(select(User).where(User.id == data["sub"]))).scalar_one_or_none()
    if user is None or not user.is_active or user.token_version != int(data.get("tv", 0)):
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    jti = data.get("jti")
    now = datetime.now(timezone.utc)
    stored = (
        await session.execute(select(RefreshTokenRecord).where(RefreshTokenRecord.jti == jti))
    ).scalar_one_or_none()
    if stored is None:
        raise HTTPException(status_code=401, detail="Refresh session not found")
    if stored.revoked_at is not None or stored.replaced_by_jti is not None:
        # Refresh token reuse detected -> revoke entire token family
        await session.execute(
            update(RefreshTokenRecord)
            .where(RefreshTokenRecord.token_family == stored.token_family, RefreshTokenRecord.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await session.commit()
        raise HTTPException(status_code=401, detail="Refresh token reuse detected; session family revoked")

    exp = stored.expires_at if stored.expires_at.tzinfo else stored.expires_at.replace(tzinfo=timezone.utc)
    if exp <= now:
        raise HTTPException(status_code=401, detail="Refresh token expired")

    new_response = await _issue_session_tokens(user, session, client_name=stored.client_name, family=stored.token_family)
    new_refresh_data = decode_token(new_response.refresh_token, expected_type=REFRESH)
    stored.revoked_at = now
    stored.replaced_by_jti = new_refresh_data.get("jti") if new_refresh_data else "rotated"
    await session.commit()
    return new_response


@router.post("/logout")
async def logout(
    request: Request,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    payload: LogoutRequest | None = None,
):
    """Revoke current access token and associated refresh session(s)."""
    now = datetime.now(timezone.utc)
    token_payload = getattr(request.state, "auth_token_payload", None)
    if token_payload and token_payload.get("jti"):
        jti = str(token_payload["jti"])
        if await session.get(RevokedTokenRecord, jti) is None:
            exp_ts = token_payload.get("exp")
            expires_at = (
                datetime.fromtimestamp(exp_ts, tz=timezone.utc)
                if isinstance(exp_ts, (int, float))
                else now + timedelta(hours=1)
            )
            session.add(
                RevokedTokenRecord(
                    jti=jti,
                    user_id=current_user.id,
                    token_type=ACCESS,
                    expires_at=expires_at,
                )
            )

    if payload and payload.all_sessions:
        current_user.token_version += 1
        await session.execute(
            update(RefreshTokenRecord)
            .where(RefreshTokenRecord.user_id == current_user.id, RefreshTokenRecord.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    elif payload and payload.refresh_token:
        rdata = decode_token(payload.refresh_token, expected_type=REFRESH)
        if rdata and rdata.get("sub") == current_user.id and rdata.get("jti"):
            await session.execute(
                update(RefreshTokenRecord)
                .where(RefreshTokenRecord.jti == rdata["jti"], RefreshTokenRecord.user_id == current_user.id)
                .values(revoked_at=now)
            )

    await session.commit()
    return {"status": "logged_out"}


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


# ── Passkey & Biometrics Endpoints ──────────────────────────────────────────


@router.get("/passkey/status", response_model=PasskeyStatusResponse)
async def passkey_status(session: Annotated[AsyncSession, Depends(get_session)]):
    """Retrieve owner and passkey status without mutating database state."""
    owner = await _find_owner(session)
    if owner is None:
        return PasskeyStatusResponse(
            has_owner=False,
            has_passkeys=False,
            has_master_passkey=False,
            owner_username="",
            passkeys_count=0,
        )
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
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Generate WebAuthn creation options for the authenticated user."""
    passkeys = await _get_owner_passkeys(current_user.id, session)
    existing_creds = [{"credential_id": p.credential_id} for p in passkeys]

    options_dict, challenge = create_passkey_registration_options(
        user_id=current_user.id,
        user_name=current_user.username,
        user_display_name=f"{current_user.username} ({current_user.role})",
        existing_credentials=existing_creds,
    )

    session_id = str(uuid4())
    challenge_store.set(f"reg:{current_user.id}:{session_id}", challenge)
    return PasskeyRegistrationOptionsResponse(options=options_dict, session_id=session_id)


@router.post("/passkey/register/verify", response_model=AuthResponse)
async def passkey_register_verify(
    payload: PasskeyRegistrationVerifyRequest,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Verify WebAuthn attestation response and attach Passkey credential to authenticated user."""
    expected_challenge = challenge_store.get_and_consume(f"reg:{current_user.id}:{payload.session_id}")
    if not expected_challenge:
        raise HTTPException(status_code=400, detail="Registration session expired or invalid. Please try again.")

    origin = request.headers.get("origin")
    try:
        verification = verify_passkey_registration(
            credential_json=json.dumps(payload.credential),
            expected_challenge=expected_challenge,
            origin=origin,
        )
    except Exception as e:
        logger.warning("Passkey registration verification failed: %s", e)
        raise HTTPException(status_code=400, detail="Passkey verification failed")

    credential_id = b64url_encode(verification.credential_id)
    public_key = b64url_encode(verification.credential_public_key)
    aaguid_str = str(verification.aaguid) if verification.aaguid else None

    existing = await session.execute(
        select(UserPasskey).where(UserPasskey.credential_id == credential_id)
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="This passkey is already enrolled.")

    passkey_entry = UserPasskey(
        user_id=current_user.id,
        credential_id=credential_id,
        public_key=public_key,
        sign_count=verification.sign_count,
        device_name=payload.device_name or "Windows Hello / Passkey",
        aaguid=aaguid_str,
        transports=payload.credential.get("response", {}).get("transports", ["internal"]),
        last_used_at=datetime.now(timezone.utc),
    )
    session.add(passkey_entry)
    current_user.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(current_user)
    return await _issue_session_tokens(current_user, session)


@router.post("/passkey/authenticate/options", response_model=PasskeyAuthOptionsResponse)
async def passkey_auth_options(session: Annotated[AsyncSession, Depends(get_session)]):
    """Generate WebAuthn assertion options for enrolled passkey credentials."""
    owner = await _find_owner(session)
    if owner is None:
        raise HTTPException(status_code=404, detail="No owner account initialized. Register first.")
    passkeys = await _get_owner_passkeys(owner.id, session)
    credentials = [{"credential_id": p.credential_id} for p in passkeys]
    options_dict, challenge = create_passkey_auth_options(credentials=credentials)

    session_id = str(uuid4())
    challenge_store.set(f"auth:{session_id}", challenge)
    return PasskeyAuthOptionsResponse(options=options_dict, session_id=session_id)


@router.post("/passkey/authenticate/verify", response_model=AuthResponse)
async def passkey_auth_verify(
    payload: PasskeyAuthVerifyRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Verify WebAuthn assertion signature, update counter, and grant access."""
    expected_challenge = challenge_store.get_and_consume(f"auth:{payload.session_id}")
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

    user = (await session.execute(select(User).where(User.id == passkey_entry.user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="User account is deactivated.")

    origin = request.headers.get("origin")
    try:
        verification = verify_passkey_auth(
            credential_json=json.dumps(payload.credential),
            expected_challenge=expected_challenge,
            credential_public_key=b64url_decode(passkey_entry.public_key),
            credential_current_sign_count=passkey_entry.sign_count,
            origin=origin,
        )
    except Exception as e:
        logger.warning("Passkey auth failed: %s", e)
        raise HTTPException(status_code=401, detail="Passkey verification failed")

    passkey_entry.sign_count = verification.new_sign_count
    passkey_entry.last_used_at = datetime.now(timezone.utc)
    user.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(user)
    return await _issue_session_tokens(user, session)


@router.post("/passkey/master-login", response_model=AuthResponse)
async def master_passkey_login(
    payload: MasterPasskeyLoginRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Unlock via configured Master Passkey / PIN."""
    owner = await _find_owner(session)
    if owner is None or not owner.is_active:
        raise HTTPException(status_code=401, detail="Invalid Master Passkey / PIN.")

    valid = False
    if owner.master_passkey_hash and verify_password(payload.passkey, owner.master_passkey_hash):
        valid = True
    elif os.getenv("MASTER_PASSKEY") and secrets.compare_digest(payload.passkey, os.getenv("MASTER_PASSKEY", "")):
        valid = True

    if not valid:
        raise HTTPException(status_code=401, detail="Invalid Master Passkey / PIN.")

    owner.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(owner)
    return await _issue_session_tokens(owner, session)


@router.post("/passkey/master-set")
async def master_passkey_set(
    payload: MasterPasskeySetRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Set or update the Master Passkey / PIN for the authenticated user."""
    current_user.master_passkey_hash = hash_password(payload.passkey)
    await session.commit()
    return {"status": "success", "message": "Master Passkey updated successfully."}


@router.get("/passkey/credentials", response_model=list[PasskeyCredentialRead])
async def list_passkeys(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    result = await session.execute(
        select(UserPasskey).where(UserPasskey.user_id == current_user.id).order_by(UserPasskey.created_at.desc())
    )
    return [
        PasskeyCredentialRead(
            id=c.id,
            credential_id=c.credential_id,
            device_name=c.device_name,
            created_at=c.created_at,
            last_used_at=c.last_used_at,
        )
        for c in result.scalars().all()
    ]


@router.delete("/passkey/credentials/{credential_id}")
async def delete_passkey(
    credential_id: str,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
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


# ── Biometrics Endpoints ────────────────────────────────────────────────────


@router.get("/biometrics/status", response_model=BiometricStatusResponse)
async def biometric_status(session: Annotated[AsyncSession, Depends(get_session)]):
    """Check owner biometric enrollment status without auto-provisioning accounts."""
    owner = await _find_owner(session)
    if owner is None:
        return BiometricStatusResponse(
            has_owner=False,
            has_biometrics=False,
            has_passkeys=False,
            has_master_passkey=False,
            owner_username="",
            enrolled_types=[],
            biometrics_count=0,
            passkeys_count=0,
        )
    passkeys = await _get_owner_passkeys(owner.id, session)
    biometrics = await _get_owner_biometrics(owner.id, session)
    enrolled_types = sorted({b.biometric_type for b in biometrics})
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
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Enroll a biometric template for the authenticated user with encrypted vector storage."""
    salt = generate_biometric_salt()
    t_hash = hash_biometric_template(payload.template, salt)
    encrypted_vec = encrypt_biometric_vector(payload.template)

    sanitized_meta = {
        k: v for k, v in (payload.metadata or {}).items()
        if str(k).lower() not in ("ref_template", "template", "secret", "token")
    }

    entry = UserBiometric(
        user_id=current_user.id,
        biometric_type=payload.biometric_type,
        template_hash=t_hash,
        salt=salt,
        label=payload.label or f"Owner {payload.biometric_type.capitalize()}",
        confidence_threshold=0.85,
        encrypted_template=encrypted_vec,
        metadata_json=sanitized_meta,
        last_used_at=datetime.now(timezone.utc),
    )
    session.add(entry)
    current_user.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(current_user)
    return await _issue_session_tokens(current_user, session)


@router.post("/biometrics/verify", response_model=AuthResponse)
async def biometric_verify(
    payload: BiometricVerifyRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Verify biometric scan strictly against enrolled profiles of the matching biometric_type."""
    owner = await _find_owner(session)
    if owner is None or not owner.is_active:
        raise HTTPException(status_code=404, detail="No enrolled biometric found.")

    biometrics = await _get_owner_biometrics(owner.id, session)
    matching_entries = [b for b in biometrics if b.biometric_type == payload.biometric_type]
    if not matching_entries:
        raise HTTPException(
            status_code=404,
            detail=f"No enrolled {payload.biometric_type} biometric found. Please enroll first.",
        )

    matched_entry = None
    highest_score = 0.0

    for entry in matching_entries:
        is_valid, score = verify_live_biometric(
            incoming_template=payload.template,
            stored_hash=entry.template_hash,
            stored_salt=entry.salt,
            stored_template_encrypted=entry.encrypted_template,
            threshold=entry.confidence_threshold,
        )
        if is_valid and score >= highest_score:
            matched_entry = entry
            highest_score = score

    if not matched_entry:
        raise HTTPException(
            status_code=401,
            detail="Biometric verification failed. Scanned signature did not match enrolled profile.",
        )

    matched_entry.last_used_at = datetime.now(timezone.utc)
    owner.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(owner)
    return await _issue_session_tokens(owner, session)


@router.get("/biometrics/list", response_model=list[BiometricRead])
async def list_biometrics(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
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


# ── Scoped API Key Endpoints ────────────────────────────────────────────────


@router.post("/api-key", response_model=ApiKeyResponse)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    current_user: Annotated[User, Depends(require_roles(ROLE_ADMIN, ROLE_DEVELOPER))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Generate a scoped, expiring API key for CLI/VS Code/automation."""
    scopes = [s for s in payload.scopes if s in VALID_API_KEY_SCOPES]
    if not scopes:
        raise HTTPException(status_code=400, detail="At least one valid scope is required")
    if "admin" in scopes and current_user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admin users may mint admin-scoped API keys")

    now = datetime.now(timezone.utc)
    if payload.rotate:
        await session.execute(
            update(ApiKeyRecord)
            .where(ApiKeyRecord.user_id == current_user.id, ApiKeyRecord.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        current_user.api_key_hash = None
        current_user.api_key_name = None

    plaintext = f"aidev_{secrets.token_urlsafe(32)}"
    expires_at = now + timedelta(days=payload.expires_in_days) if payload.expires_in_days else None
    record = ApiKeyRecord(
        user_id=current_user.id,
        name=payload.name,
        key_prefix=plaintext[:12],
        key_hash=hash_api_key(plaintext),
        scopes_json=scopes,
        expires_at=expires_at,
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return ApiKeyResponse(
        id=record.id,
        api_key=plaintext,
        name=record.name,
        key_prefix=record.key_prefix,
        scopes=scopes,
        expires_at=expires_at,
    )


@router.get("/api-keys", response_model=list[ApiKeyListItem])
async def list_api_keys(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    result = await session.execute(
        select(ApiKeyRecord).where(ApiKeyRecord.user_id == current_user.id).order_by(ApiKeyRecord.created_at.desc())
    )
    return [
        ApiKeyListItem(
            id=k.id,
            name=k.name,
            key_prefix=k.key_prefix,
            scopes=list(k.scopes_json or []),
            expires_at=k.expires_at,
            revoked_at=k.revoked_at,
            last_used_at=k.last_used_at,
            created_at=k.created_at,
        )
        for k in result.scalars().all()
    ]


@router.delete("/api-key/{key_id}")
async def revoke_api_key_by_id(
    key_id: str,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    rec = (
        await session.execute(
            select(ApiKeyRecord).where(ApiKeyRecord.id == key_id, ApiKeyRecord.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="API key not found")
    rec.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    return {"status": "revoked", "id": key_id}


@router.post("/api-key/revoke")
async def revoke_api_key(
    current_user: Annotated[User, Depends(require_roles(ROLE_ADMIN, ROLE_DEVELOPER))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    now = datetime.now(timezone.utc)
    await session.execute(
        update(ApiKeyRecord)
        .where(ApiKeyRecord.user_id == current_user.id, ApiKeyRecord.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    current_user.api_key_hash = None
    current_user.api_key_name = None
    await session.commit()
    return {"status": "revoked"}


# ── Secret Key Rotation Endpoint ────────────────────────────────────────────


@router.post("/secrets/rotate-encryption-key")
async def rotate_stored_secrets(
    current_user: Annotated[User, Depends(require_roles(ROLE_ADMIN))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Re-encrypt stored GitHub tokens and biometric vectors onto the active primary Fernet key."""
    rotated_connections = 0
    rotated_biometrics = 0

    conns = (await session.execute(select(GitHubConnection).where(GitHubConnection.token_encrypted.isnot(None)))).scalars().all()
    for conn in conns:
        if conn.token_encrypted:
            conn.token_encrypted = rotate_secret(conn.token_encrypted)
            rotated_connections += 1

    bios = (await session.execute(select(UserBiometric).where(UserBiometric.encrypted_template.isnot(None)))).scalars().all()
    for bio in bios:
        if bio.encrypted_template:
            bio.encrypted_template = rotate_secret(bio.encrypted_template)
            rotated_biometrics += 1

    await session.commit()
    return {
        "status": "rotated",
        "rotated_connections": rotated_connections,
        "rotated_biometrics": rotated_biometrics,
    }
