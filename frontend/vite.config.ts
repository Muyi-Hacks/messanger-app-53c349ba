import path from "node:path";
import { TanStackRouterVite } from "@tanstack/router-vite-plugin";
import react from "@vitejs/plugin-react-swc";
import { defineConfig } from "vite";

// Get the base domain from environment variable
const allowedDomain = process.env.VITE_ALLOWED_HOST || 'localhost';
// Get the base domain for protocol detection (strip subdomains)
const baseDomain = process.env.DOMAIN || 'localhost';

// https://vitejs.dev/config/
export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  plugins: [react(), TanStackRouterVite()],
  server: {
    host: '0.0.0.0', // Listen on all network interfaces inside container
    port: 80,
    hmr: {
      // Configure HMR for proxy environments - use base domain for protocol detection
      clientPort: process.env.VITE_HMR_PORT ? parseInt(process.env.VITE_HMR_PORT) : (baseDomain === 'localhost' ? 80 : 443),
      protocol: baseDomain === 'localhost' ? 'ws' : 'wss'
    },
    // SECURE: Only allow requests from our domain and its subdomains
    allowedHosts: [
      // Allow the base domain itself
      allowedDomain,
      // Allow any subdomain of the base domain using regex
      new RegExp(`^(.+\.)?${allowedDomain.replace(/\./g, '\\.')}$`)
    ]
  }
});
