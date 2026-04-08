'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

const AUTH_STORAGE_KEY = 'mmmAuth';

export default function Home() {
  const router = useRouter();

  useEffect(() => {
    const auth = typeof window !== 'undefined' ? sessionStorage.getItem(AUTH_STORAGE_KEY) : null;
    if (auth) {
      router.replace('/home');
    } else {
      router.replace('/login');
    }
  }, [router]);

  return (
    <main className="min-h-screen bg-slate-950 flex items-center justify-center">
      <span className="text-slate-400">Redirecting…</span>
    </main>
  );
}
