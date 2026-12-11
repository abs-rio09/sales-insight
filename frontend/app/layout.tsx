import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";
export const metadata: Metadata = { title: "Sales Insight | Development preview", description: "A local development foundation for sales analytics and customer insights.", robots: { index: false, follow: false } };
export default function RootLayout({children}: {children: ReactNode}) {
  return <html lang="en"><body className="min-h-screen"><a className="sr-only focus:not-sr-only" href="#content">Skip to content</a><header className="border-b border-border bg-white"><nav aria-label="Main navigation" className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4"><Link className="font-bold text-xl text-primary" href="/">Sales Insight</Link><div className="flex flex-wrap gap-4 text-sm font-medium"><Link href="/demo/mining">Mining demo</Link><Link href="/dashboard">Dashboard status</Link><Link href="/login">Login status</Link></div></nav></header><main id="content" className="mx-auto max-w-6xl px-5 py-10">{children}</main><footer className="mx-auto max-w-6xl px-5 py-8 text-sm text-foreground">Local development only · No real data or accounts</footer></body></html>;
}
