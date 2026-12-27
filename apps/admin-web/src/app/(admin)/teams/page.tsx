import type { Metadata } from "next";
import { TomatoTeamsContainer } from "@/features/tomato/components/TomatoTeamsContainer";

export const metadata: Metadata = {
  title: "Teams",
  description: "Manage Tomato teams, API keys, routing, and budgets.",
};

export default function TeamsPage() {
  return <TomatoTeamsContainer />;
}
