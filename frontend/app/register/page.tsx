'use client';

import { useRouter } from 'next/navigation';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';

export default function RegisterPage() {
  const router = useRouter();

  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4">
      <Card className="w-full max-w-sm border-white/10 bg-black/50 text-center backdrop-blur-xl">
        <CardHeader>
          <div className="mx-auto mb-2 text-3xl">🛡️</div>
          <CardTitle>Personal Workstation Mode</CardTitle>
          <CardDescription>
            Multi-user sign-up is replaced by personal Windows Hello & Biometric Passkey authentication.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Button
            onClick={() => router.replace('/login')}
            className="w-full bg-blue-600 hover:bg-blue-500"
          >
            Go to Biometric Lockscreen
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
