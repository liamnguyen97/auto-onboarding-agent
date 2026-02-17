'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    // Redirect to onboarding page
    router.push('/onboarding');
  }, [router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-purple-50">
      <div className="text-center">
        <div className="text-6xl mb-4">🤖</div>
        <h1 className="text-2xl font-bold text-gray-800 mb-2">
          AI Onboarding Assistant
        </h1>
        <p className="text-gray-600">Redirecting to onboarding page...</p>
      </div>
    </div>
  );
}
