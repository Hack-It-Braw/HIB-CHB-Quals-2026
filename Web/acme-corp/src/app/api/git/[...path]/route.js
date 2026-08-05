import { NextResponse } from "next/server";
import fs from "fs";
import path from "path";

export async function GET(request, { params }) {
  const { path: routePath } = await params;

  if (!routePath || routePath.length === 0) {
    return new NextResponse("Not Found", { status: 404 });
  }

  const acceptHeader = request.headers.get("accept") || "";
  const secFetchDest = request.headers.get("sec-fetch-dest") || "";

  if (acceptHeader.includes("text/html") || secFetchDest === "document") {
    return new NextResponse(
      "403 Forbidden - Direct browser access is not allowed.",
      { status: 403 },
    );
  }

  const safePath = routePath.join("/").replace(/\.\./g, "");

  const gitDirPath = path.join(process.cwd(), "hidden-git");
  const targetFilePath = path.join(gitDirPath, safePath);

  try {
    const stats = fs.statSync(targetFilePath);
    if (!stats.isFile()) {
      return new NextResponse("Not Found", { status: 404 });
    }

    const fileBuffer = fs.readFileSync(targetFilePath);
    return new NextResponse(fileBuffer, {
      headers: {
        "Content-Type": "application/octet-stream",
      },
    });
  } catch (error) {
    return new NextResponse("Not Found", { status: 404 });
  }
}
