import type { Metadata } from "next";
import { TomatoTracesContainer } from "@/features/tomato/components/TomatoTracesContainer";

export const metadata: Metadata = {
  title: "Traces",
  description: "Inspect Tomato gateway request traces.",
};

export default function TracesPage() {
  return <TomatoTracesContainer />;
}
