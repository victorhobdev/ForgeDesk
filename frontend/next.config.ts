import type { NextConfig } from "next";

const backendApiBaseUrl =
  process.env.BACKEND_INTERNAL_API_BASE_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  'http://localhost:8000';

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: '/backend-api/:path*',
        destination: `${backendApiBaseUrl.replace(/\/$/, '')}/:path*`,
      },
    ];
  },
};

export default nextConfig;
