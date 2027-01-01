import { index, layout, route, type RouteConfig } from "@react-router/dev/routes";

export default [
  index("shop/home.tsx"),
  route("c/:slug", "shop/list.tsx", { id: "category" }),
  route("plants", "shop/list.tsx", { id: "plants" }),
  route("p/:slug", "shop/plant.tsx"),
  route("cart", "shop/cart.tsx"),
  route("checkout", "shop/checkout.tsx"),
  route("login", "shop/login.tsx"),
  route("orders", "shop/orders.tsx"),
  route("orders/:number", "shop/order.tsx"),
  route("orders/:number/refund", "shop/refund.tsx"),
  route("account", "shop/account.tsx"),
  route("policies/:name", "shop/policy.tsx"),
  route("sitemap.xml", "shop/sitemap.ts", { id: "sitemap" }),
  route("robots.txt", "shop/sitemap.ts", { id: "robots" }),
  layout("staff/frame.tsx", [
    route("staff", "staff/home.tsx"),
    route("staff/orders", "staff/orders.tsx", { id: "staff-orders" }), route("staff/orders/:number", "staff/order.tsx", { id: "staff-order" }),
    route("staff/products", "staff/products.tsx"), route("staff/products/upload", "staff/upload.tsx"), route("staff/products/:id", "staff/product.tsx"),
    route("staff/categories", "staff/categories.tsx"), route("staff/categories/:id", "staff/category.tsx"),
    route("staff/stock", "staff/stock.tsx"), route("staff/cash", "staff/cash.tsx"),
    route("staff/sales", "staff/sales.tsx"), route("staff/refunds", "staff/refunds.tsx"), route("staff/changes", "staff/changes.tsx"), route("staff/settings", "staff/settings.tsx"), route("staff/banner", "staff/banner.tsx"),
    route("staff/shops", "staff/shops.tsx"), route("staff/shops/:id", "staff/shop.tsx"), route("staff/people", "staff/people.tsx"), route("staff/people/:id", "staff/person.tsx"),
    route("staff/live", "staff/live.tsx"), route("staff/crashes", "staff/crashes.tsx"), route("staff/health", "staff/health.tsx"),
    route("deliver", "staff/deliver.tsx"), route("deliver/:number", "staff/delivery.tsx"),
  ]),
] satisfies RouteConfig;
