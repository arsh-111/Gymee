import { api, fileBody, unwrap } from "@/lib/api";

/** B11: the server checks, resizes and strips the photo; this only sends it. */
export async function uploadPhoto(memberId: string, photo: File) {
  return unwrap(
    await api.POST("/api/v1/members/{member_id}/photo", {
      params: { path: { member_id: memberId } },
      ...fileBody("photo", photo),
    }),
  );
}
