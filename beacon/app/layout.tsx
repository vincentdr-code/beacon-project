import type { Metadata, Viewport } from "next";
import { Instrument_Sans, Instrument_Serif } from "next/font/google";
import Script from "next/script";
import "./globals.css";

// NPS widget (nps/ in this repo). Both vars must be set at build time to enable it.
const npsSrc = process.env.NEXT_PUBLIC_NPS_SRC;
const npsSurvey = process.env.NEXT_PUBLIC_NPS_SURVEY;

const instrumentSans = Instrument_Sans({
  subsets: ["latin"],
  variable: "--font-instrument-sans",
});

const instrumentSerif = Instrument_Serif({
  weight: "400",
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--font-instrument-serif",
});

export const metadata: Metadata = {
  title: "Beacon — Prospect Finder",
  description: "Describe your ideal client. Find who's hiring — and who to call.",
  appleWebApp: {
    capable: true,
    title: "Beacon",
    statusBarStyle: "black-translucent",
  },
};

export const viewport: Viewport = {
  themeColor: "#1C1C1A",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body
        className={`${instrumentSans.variable} ${instrumentSerif.variable} font-sans bg-[#FAFAF8] text-neutral-900 min-h-screen antialiased`}
      >
        {children}
        {npsSrc && npsSurvey && (
          <Script
            src={npsSrc}
            data-survey={npsSurvey}
            data-intent="general"
            data-auto="false"
            strategy="afterInteractive"
          />
        )}
      </body>
    </html>
  );
}
