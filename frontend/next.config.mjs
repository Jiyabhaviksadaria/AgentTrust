/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/:path((?!_next|api|favicon.ico).*)',
        destination: '/',
      },
    ];
  },
};

export default nextConfig;
