import { Suspense } from "react";
import AppShell from "@/components/AppShell";
import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Vendor Quotation Engine",
  description: "Intelligent procurement dashboard",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full">
      {/* usePathname()/localStorage are only known in the browser; with Cache
          Components the shell must sit inside Suspense so pages can prerender. */}
      <Suspense fallback={null}>
        <AppShell>{children}</AppShell>
      </Suspense>
      </body>
    </html>
  );
}
