import "./globals.css";
import Link from "next/link";
import type { ReactNode } from "react";

export const metadata = { title: "incubator-pulse", description: "Portfolio monitoring from founder updates" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="top">
          <Link href="/" className="brand">incubator-pulse</Link>
          <nav>
            <Link href="/">Portfolio</Link>
            <Link href="/intros">Mentor intros</Link>
          </nav>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
