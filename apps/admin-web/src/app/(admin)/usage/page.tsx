import type { Metadata } from "next";
import { TomatoUsageContainer } from "@/features/tomato/components/TomatoUsageContainer";

export const metadata: Metadata = {
  title: "Usage",
  description: "Inspect Tomato token usage and spend.",
};

export default function UsagePage() {
  return <TomatoUsageContainer />;
}
