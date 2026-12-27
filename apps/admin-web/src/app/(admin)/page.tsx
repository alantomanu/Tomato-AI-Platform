import type { Metadata } from "next";
import { DashboardContainer } from "@/features/dashboard";

export const metadata: Metadata = {
  title: "Dashboard",
  description:
    "Tomato AI home: overview and link to applications.",
};

export default function HomePage() {
  return <DashboardContainer />;
}
