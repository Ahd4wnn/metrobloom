import { reactRouter } from "@react-router/dev/vite";
import { defineConfig } from "vite";

// While developing, this stands in for Nginx: the API and photos come from the same address as the site.
const api = process.env.API_URL ?? "http://127.0.0.1:8000";
export default defineConfig({ plugins: [reactRouter()], resolve: { tsconfigPaths: true }, cacheDir: process.env.VITE_CACHE, server: { proxy: { "/api": api, "/media": api } } });
