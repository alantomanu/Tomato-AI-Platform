import type { Metadata } from "next";
import { ApiApplicationsContainer } from "@/features/api-applications";

export const metadata: Metadata = {
  title: "Applications",
  description: "Manage client credentials and application status.",
};

export default function ApplicationsPage() {
  return <ApiApplicationsContainer />;
}
