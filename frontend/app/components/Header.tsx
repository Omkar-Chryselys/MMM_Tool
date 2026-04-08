'use client';

import Image from 'next/image';
import { useEffect, useState, useRef } from 'react';
import { useRouter } from 'next/navigation';

const AUTH_STORAGE_KEY = 'mmmAuth';

type User = {
  username: string;
  name: string;
};

interface HeaderProps {
  currentPage: string;  // e.g. "Dashboard", "Experiments"
}

export default function Header({ currentPage }: HeaderProps) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement | null>(null);

  // Auth check
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) {
      router.replace('/login');
      return;
    }
    try {
      const parsed = JSON.parse(raw) as User;
      setUser(parsed);
    } catch {
      sessionStorage.removeItem(AUTH_STORAGE_KEY);
      router.replace('/login');
    }
  }, [router]);

  // Click outside to close menu
  useEffect(() => {
    if (!userMenuOpen) return;

    const handleClickOutside = (e: MouseEvent) => {
      if (
        userMenuRef.current &&
        !userMenuRef.current.contains(e.target as Node)
      ) {
        setUserMenuOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [userMenuOpen]);

  const handleLogout = () => {
    if (typeof window !== 'undefined') {
      sessionStorage.removeItem(AUTH_STORAGE_KEY);
    }
    router.replace('/login');
  };

  const userInitial = (user?.name || user?.username || '?').charAt(0).toUpperCase();

  if (!user) {
    return (
      <header className="flex h-12 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-8">
        <div className="flex items-center gap-4">
          <Image
            src="/chryselys-logo.png"
            alt="Chryselys logo"
            width={200}
            height={200}
            className="h-8 w-auto"
          />
          <span className="text-sm font-medium text-slate-600">{currentPage}</span>
        </div>
        <div className="animate-pulse rounded-full bg-slate-200 h-8 w-8" />
      </header>
    );
  }

  return (
    <header className="flex h-12 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-8">
      <div className="flex items-center gap-4">
        <Image
          src="/chryselys-logo.png"
          alt="Chryselys logo"
          width={200}
          height={200}
          className="h-16 w-auto"
        />
        {/* <span className="text-sm font-medium text-slate-600">{currentPage}</span> */}
      </div>
      
      <div ref={userMenuRef} className="relative flex items-center gap-3">
        <div className="hidden text-xs text-slate-500 sm:block">
          <p className="font-medium text-slate-700">
            {user.name || user.username}
          </p>
          <p>MMM • Chryselys</p>
        </div>
        
        <button
          type="button"
          onClick={() => setUserMenuOpen((open) => !open)}
          className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
        >
          {userInitial}
        </button>
        
        {userMenuOpen && (
          <div className="absolute right-0 top-10 w-40 rounded-lg border border-slate-200 bg-white shadow-lg text-xs">
            <button
              type="button"
              onClick={handleLogout}
              className="block w-full px-3 py-2 text-left text-slate-600 hover:bg-slate-50"
            >
              Logout
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
