import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import Script from "next/script";

import { getRuntimeRecaptchaSiteKey } from "@/lib/server/recaptcha";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "https://obruno.dev";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: "obruno.dev — Bruno R. Pianca",
  description:
    "Bruno R. Pianca — Backend, cloud e agentes de IA. Python, FastAPI, GCP e Google ADK.",
  icons: {
    icon: "/favicon.png",
  },
  openGraph: {
    title: "obruno.dev — Bruno R. Pianca",
    description: "Backend, cloud e agentes de IA. Python, FastAPI, GCP e Google ADK.",
    url: siteUrl,
    siteName: "obruno.dev",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const recaptchaSiteKey = getRuntimeRecaptchaSiteKey();

  return (
    <html
      lang="pt-BR"
      data-theme="light"
      data-recaptcha-key={recaptchaSiteKey || undefined}
      className={`${inter.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <body>
        {recaptchaSiteKey ? (
          <Script
            src={`https://www.google.com/recaptcha/enterprise.js?render=${encodeURIComponent(recaptchaSiteKey)}`}
            strategy="afterInteractive"
          />
        ) : null}
        {children}
      </body>
    </html>
  );
}
