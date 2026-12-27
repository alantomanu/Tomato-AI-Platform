import type { Metadata } from "next";
import { DashboardContainer } from "@/features/dashboard";

export const metadata: Metadata = {
  title: "Dashboard",
  description:
    "Tomato AI home: gateway overview and operator links.",
};

export default function HomePage() {
  return <DashboardContainer />;
}
