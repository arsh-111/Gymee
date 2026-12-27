import { HomePage } from "@/features/home-page/home-page";

// The public page. Signed-in people go on from "Sign in": the sign-in screen sends each
// role to its own home.
export default function RootPage() {
  return <HomePage />;
}
