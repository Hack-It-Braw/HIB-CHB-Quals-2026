/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  async rewrites() {
    return [
      {
        source: "/.git/:path*",
        destination: "/api/git/:path*",
      },
    ];
  },
};

export default nextConfig;
