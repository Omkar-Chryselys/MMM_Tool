'use client';

import Image from 'next/image';
import { useState } from 'react';
import { useRouter } from 'next/navigation';

const AUTH_STORAGE_KEY = 'mmmAuth';

const validUsers: Record<string, string> = {
  'satya@chryselys.com': 'admin123',
  'aditya@chryselys.com': 'admin123',
  'john@chryselys.com': 'admin123',
  'madhukar@chryselys.com': 'admin123',
};

function normalizeUsername(raw: string) {
  const value = raw.trim().toLowerCase();
  if (!value) return '';
  // If user types just "satya", treat it as "satya@chryselys.com"
  if (!value.includes('@')) {
    return `${value}@chryselys.com`;
  }
  return value;
}

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    const u = normalizeUsername(username);
    const p = password.trim();

    if (!u || !p) {
      setError('Please enter both email and password.');
      return;
    }

    if (validUsers[u] === p) {
      try {
        sessionStorage.setItem(
          AUTH_STORAGE_KEY,
          JSON.stringify({ username: u, name: u })
        );
        router.push('/home');
      } catch {
        setError('Could not sign you in. Please try again.');
      }
    } else {
      setError('Invalid email or password.');
    }
  };

  return (
    <main className="min-h-screen bg-slate-100 flex items-center justify-center px-4 py-8">
      <div className="w-full max-w-6xl bg-white rounded-3xl shadow-2xl overflow-hidden flex flex-col lg:flex-row">
        {/* Left: Dark branding panel */}
        <section className="relative w-full lg:w-1/2 bg-slate-900 text-white px-8 lg:px-12 py-10 lg:py-12 flex flex-col justify-between">
          <header className="flex items-center gap-3">
            <Image
              src="/chryselys-logo.png" // ensure this is in /public
              alt="Chryselys logo"
              width={400}
              height={400}
              className="h-32 w-auto"
              priority
            />
          </header>

          <div className="mt-16 mb-12 max-w-md">
            <p className="text-xs font-semibold tracking-[0.25em] text-yellow-400 uppercase mb-4">
              SMARTER MMM ENGAGEMENT
            </p>
            <h1 className="text-3xl lg:text-4xl font-bold leading-snug mb-4">
              Powered by <span className="text-yellow-400">AI.</span>
            </h1>
            <p className="text-sm text-slate-200 leading-relaxed">
              Chryselys&apos;s intelligent MMM platform — track marketing impact, surface ROI insights, and optimize spend allocation.
            </p>
          </div>

          <div className="pointer-events-none absolute -bottom-16 -left-20 w-56 h-56 rounded-full bg-gradient-to-tr from-yellow-500/40 via-amber-400/10 to-transparent blur-3xl" />
        </section>

        {/* Right: Login area */}
        <section className="w-full lg:w-1/2 bg-slate-50 flex items-center justify-center px-6 py-10 lg:px-12">
          <div className="w-full max-w-sm">
            <div className="bg-white rounded-3xl border border-slate-200 shadow-md px-8 py-9">
              <div className="mb-8">
                <h2 className="text-2xl font-semibold text-slate-900 mb-1">Welcome back</h2>
                <p className="text-sm text-slate-500">Sign in to your MMM dashboard</p>
              </div>

              <form onSubmit={handleSubmit} className="space-y-5">
                {error && (
                  <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-sm text-amber-800">
                    {error}
                  </div>
                )}

                <div>
                  <label
                    htmlFor="username"
                    className="block text-xs font-semibold text-slate-700 mb-2 tracking-wide"
                  >
                    Email address
                  </label>
                  <input
                    id="username"
                    type="email"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="you@chryselys.com"
                    autoComplete="username"
                    className="w-full px-4 py-3 rounded-xl border border-slate-200 bg-slate-50/60 text-sm placeholder-slate-400 focus:border-slate-900 focus:ring-2 focus:ring-slate-900/10 focus:outline-none transition-all"
                  />
                </div>

                <div>
                  <label
                    htmlFor="password"
                    className="block text-xs font-semibold text-slate-700 mb-2 tracking-wide"
                  >
                    Password
                  </label>
                  <input
                    id="password"
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    autoComplete="current-password"
                    className="w-full px-4 py-3 rounded-xl border border-slate-200 bg-slate-50/60 text-sm placeholder-slate-400 focus:border-slate-900 focus:ring-2 focus:ring-slate-900/10 focus:outline-none transition-all"
                  />
                </div>

                <button
                  type="submit"
                  className="mt-1 w-full bg-yellow-400 hover:bg-yellow-500 text-slate-900 font-semibold py-3.5 rounded-xl shadow-md hover:shadow-lg transition-all text-sm tracking-wide"
                >
                  Sign in
                </button>
              </form>
            </div>

            <p className="mt-4 text-center text-xs text-slate-500">
              Use your Chryselys credentials to sign in.
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}