import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Logistics & Fleet Telemetry AI Copilot",
  description:
    "Surabaya & East Java fleet route analytics, shipment anomaly detection, and SCOR performance scorecard.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
