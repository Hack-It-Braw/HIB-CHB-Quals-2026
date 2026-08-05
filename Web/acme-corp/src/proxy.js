import { NextResponse } from "next/server";
import { jwtVerify } from "jose";

const secret = new TextEncoder().encode(
  process.env.JWT_SECRET || "H1B_53CR3T_K3Y_2026_JWT",
);

export async function proxy(request) {
  if (request.nextUrl.pathname.startsWith("/admin")) {
    if (request.headers.get("x-internal-subrequest") !== "1") {
      return NextResponse.redirect(new URL("/", request.url));
    }

    const sessionCookie = request.cookies.get("session")?.value;

    if (!sessionCookie) {
      return new NextResponse("Unauthorized: Missing JWT Session", {
        status: 401,
      });
    }

    try {
      const { payload } = await jwtVerify(sessionCookie, secret);

      if (payload.role !== "admin") {
        return new NextResponse("Forbidden: Insufficient Role", {
          status: 403,
        });
      }

      return NextResponse.next();
    } catch (error) {
      return new NextResponse("Unauthorized: Invalid JWT Token", {
        status: 401,
      });
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/admin/:path*"],
};
