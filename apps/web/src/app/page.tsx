import { redirect } from "next/navigation";

// The sign-in screen decides where each role goes next.
export default function RootPage() {
  redirect("/login");
}
