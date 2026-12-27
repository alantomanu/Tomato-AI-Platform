import type { Metadata, Viewport } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages, getTranslations } from "next-intl/server";
import { Manrope } from "next/font/google";
import {
  BRAND_THEME_COLOR_DARK,
  BRAND_THEME_COLOR_LIGHT,
  FSDP_LIGHT_THEME_ATTRIBUTE,
} from "@fsdp/design-tokens/theme-meta";
import "./globals.css";

const manrope = Manrope({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-manrope",
  display: "swap",
});

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("layout");

  return {
    title: {
      default: t("metadata_title_default"),
      template: t("metadata_title_template"),
    },
    description: t("metadata_description"),
    applicationName: "Tomato AI Platform",
  };
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: BRAND_THEME_COLOR_LIGHT },
    { media: "(prefers-color-scheme: dark)", color: BRAND_THEME_COLOR_DARK },
  ],
};

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html
      lang={locale}
      data-theme={FSDP_LIGHT_THEME_ATTRIBUTE}
      className={`${manrope.variable} h-full`}
    >
      <body className="h-full bg-surface font-sans antialiased text-onSurface">
        <NextIntlClientProvider locale={locale} messages={messages}>
          {children}
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
