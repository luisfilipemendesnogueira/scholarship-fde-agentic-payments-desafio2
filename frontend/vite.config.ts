import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    build: { rollupOptions: { input: ["index.html", "carteira.html"] } },
    server: {
      proxy: {
        "/seller": {
          target:
            env.SELLER_PROXY_TARGET ||
            "https://iesmv4v8hj.execute-api.us-east-1.amazonaws.com",
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/seller/, ""),
        },
        "/api": {
          target:
            env.BUYER_PROXY_TARGET ||
            "https://c92i8asi3a.execute-api.us-east-1.amazonaws.com",
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ""),
        },
      },
    },
  };
});
