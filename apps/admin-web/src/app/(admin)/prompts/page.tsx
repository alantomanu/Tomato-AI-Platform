import type { Metadata } from "next";
import { TomatoPromptsContainer } from "@/features/tomato/components/TomatoPromptsContainer";

export const metadata: Metadata = {
  title: "Prompts",
  description: "Manage versioned Tomato prompts and promote without a deploy.",
};

export default function PromptsPage() {
  return <TomatoPromptsContainer />;
}
