import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Indonesian AI Voice-Agent & Call Summary Gateway",
  description:
    "Penyaringan panggilan berbahasa Indonesia (anti-penipuan OTP/APK, telemarketing, komplain, pesanan, darurat), intent routing, dan ringkasan WhatsApp otomatis.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id">
      <body>{children}</body>
    </html>
  );
}
