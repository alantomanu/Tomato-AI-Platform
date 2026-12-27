import { prepareNextIntlMessages } from "@fsdp/web-config";
import { getRequestConfig } from "next-intl/server";

export default getRequestConfig(async () => {
  const locale = "en";
  const messages = prepareNextIntlMessages(
    (await import("@fsdp/web-config/messages/en.json")).default,
  );

  return {
    locale,
    messages,
  };
});
