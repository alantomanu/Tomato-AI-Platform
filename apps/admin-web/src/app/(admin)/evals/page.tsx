import type { Metadata } from "next";
import { TomatoEvalsContainer } from "@/features/tomato/components/TomatoEvalsContainer";

export const metadata: Metadata = {
  title: "Evals",
  description: "Compare prompt versions and models.",
};

export default function EvalsPage() {
  return <TomatoEvalsContainer />;
}
