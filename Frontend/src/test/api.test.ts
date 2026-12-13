import { afterEach, describe, expect, it, vi } from "vitest";

import { registerStudent } from "../services/api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("REST API service", () => {
  it("sends registration images as multipart form data without rewriting the payload", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          ok: true,
          person_id: "S01",
          name: "Test Student",
          face_url: "/api/students/S01/face",
          images_used: 2,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const body = new FormData();
    body.append("person_id", "S01");
    body.append("name", "Test Student");
    body.append("images", new Blob(["first"]), "first.png");
    body.append("images", new Blob(["second"]), "second.png");

    await registerStudent(body);

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/students",
      expect.objectContaining({ method: "POST", body }),
    );
    expect(body.getAll("images")).toHaveLength(2);
  });
});
