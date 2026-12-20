"use strict";
/* Optional FABRIX API bridge. When the FastAPI app is available it becomes the
   authoritative store for identity, catalog, cart, favorites and orders. When it
   is not available, every page keeps using the original localStorage demo. */
(() => {
  const escapeImageAttribute = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[char]));
  const imageUtils = {
    local(product) {
      if (!product) return "";
      const candidates = [
        product.image,
        ...(Array.isArray(product.images) ? product.images : []),
      ];
      const local = candidates.find(
        (value) =>
          typeof value === "string" &&
          value.trim() &&
          !/^https?:\/\//i.test(value.trim())
      );
      return local ? local.trim() : "";
    },
    preferred(product) {
      const cloudinary =
        product && typeof product.cloudinary_url === "string"
          ? product.cloudinary_url.trim()
          : "";
      if (/^https:\/\//i.test(cloudinary)) return cloudinary;
      return imageUtils.local(product);
    },
    html(product, alt, className, options = {}) {
      const preferred = imageUtils.preferred(product);
      const fallback = imageUtils.local(product);
      if (!preferred) return "";
      const width = Number(options.width) || 600;
      const height = Number(options.height) || 450;
      const loading = options.loading === "eager" ? "eager" : "lazy";
      const fetchPriority = options.fetchPriority
        ? ` fetchpriority="${escapeImageAttribute(options.fetchPriority)}"`
        : "";
      const classes = className
        ? ` class="${escapeImageAttribute(className)}"`
        : "";
      const fallbackAttr =
        fallback && fallback !== preferred
          ? ` data-fallback="${escapeImageAttribute(fallback)}"`
          : "";
      return `<img${classes} src="${escapeImageAttribute(preferred)}"${fallbackAttr} alt="${escapeImageAttribute(alt)}" width="${width}" height="${height}" loading="${loading}" decoding="async"${fetchPriority}>`;
    },
  };
  window.FabrixImages = imageUtils;
  document.addEventListener(
    "error",
    (event) => {
      const image = event.target;
      if (!(image instanceof HTMLImageElement)) return;
      const fallback = image.getAttribute("data-fallback");
      if (fallback && image.dataset.fallbackApplied !== "1") {
        image.dataset.fallbackApplied = "1";
        image.src = fallback;
        return;
      }
      image.hidden = true;
      image.classList.add("image-fallback-failed");
    },
    true
  );

  const TOKEN_KEY = "fabrix-api-token";
  const USER_KEY = "fabrix-api-user";
  const ENABLED_KEY = "fabrix-api-enabled";
  const nativeGet = localStorage.getItem.bind(localStorage);
  const nativeSet = localStorage.setItem.bind(localStorage);
  const query = new URLSearchParams(location.search);
  const apiPort = String(window.FABRIX_API_PORT || "8000");
  const sameOriginApi = location.port === apiPort;
  const localPreview =
    /^https?:$/.test(location.protocol) && /^(127\.0\.0\.1|localhost)$/.test(location.hostname);
  const optedIn =
    query.get("api") === "1" || nativeGet(ENABLED_KEY) === "1" || localPreview;

  const read = (key, fallback) => {
    try {
      const value = JSON.parse(nativeGet(key));
      return value === null ? fallback : value;
    } catch {
      return fallback;
    }
  };

  let suppressWriteThrough = false;
  let cartTimer = null;
  const trackingWarning = (kind, error) => {
    // Keep tracking failures visible during development without exposing
    // tokens, emails, or response bodies. Shopping remains usable.
    console.warn(`[FABRIX recommendation tracking] ${kind} failed`, {
      status: error?.status ?? null,
    });
  };
  const storage = {
    set(key, value) {
      suppressWriteThrough = true;
      try {
        nativeSet(key, value);
      } finally {
        suppressWriteThrough = false;
      }
    },
  };

  const bgFor = (id) => ((Number(id) - 1) % 4) + 1;
  const catalogArray = () => {
    if (Array.isArray(window.products)) return window.products;
    if (typeof products !== "undefined" && Array.isArray(products)) {
      window.products = products;
      return products;
    }
    return null;
  };
  const INFERRED = {
    1: ["Metal", "Modern", "Silver"],
    2: ["Natural fiber", "Rustic", "Beige"],
    3: ["Natural fiber", "Minimal", "Gray"],
    4: ["Natural fiber", "Rustic", "Beige"],
    5: ["Clay", "Minimal", "Gray"],
    6: ["Wood", "Rustic", "Brown"],
    7: ["Clay", "Minimal", "Beige"],
    8: ["Metal", "Modern", "Silver"],
    9: ["Natural fiber", "Rustic", "Beige"],
    10: ["Wood", "Rustic", "Brown"],
    11: ["Clay", "Minimal", "Gray"],
    12: ["Natural fiber", "Minimal", "White"],
  };

  function mapProduct(p) {
    const list = catalogArray();
    const previous = list ? list.find((item) => item.id === p.id) || {} : {};
    const inferred = INFERRED[p.id] || [null, null, null];
    return {
      ...previous,
      id: p.id,
      slug: p.slug,
      name: p.name,
      maker: p.artisan || p.studio || previous.maker || "FABRIX Maker",
      artisan: p.artisan,
      studio: p.studio,
      price: p.price,
      category: p.category,
      tag: p.tag || p.tags?.[0] || previous.tag || "Handmade",
      bg: previous.bg || bgFor(p.id),
      stock: Number.isFinite(p.available_stock) ? p.available_stock : p.stock,
      material: p.material || inferred[0] || previous.material,
      style: p.style || inferred[1] || previous.style,
      color: p.color || inferred[2] || previous.color,
      description: p.description || previous.description,
      details: p.details || previous.details || {},
      rating: p.rating,
      reviews_count: p.reviews_count,
      image: p.image || previous.image,
      images: p.images || [],
      cloudinary_url: p.cloudinary_url || null,
      cloudinary_public_id: p.cloudinary_public_id || null,
      featured: p.featured,
      status: p.status,
    };
  }

  function mapAddress(a) {
    return {
      id: a.id,
      fullName: a.full_name,
      email: a.email,
      phone: a.phone || "",
      street: a.line1,
      city: a.city,
      country: a.country,
      postal: a.postal_code,
      isDefault: a.is_default,
    };
  }

  function mapOrder(order, ownerEmail) {
    const children = (order.seller_orders || []).map((child) => ({
      id: child.seller_order_number,
      maker: child.seller_name,
      status: child.status,
      subtotal: child.subtotal,
      shipping: child.shipping,
      total: child.total,
      lines: (child.items || []).map((item) => ({
        id: item.id,
        productId: item.product_id,
        name: item.name,
        price: item.unit_price,
        qty: item.quantity,
      })),
    }));
    const addr = order.shipping_address || {};
    return {
      id: order.order_number,
      owner: ownerEmail || order.customer_email,
      created: new Date(order.placed_at).toLocaleDateString("en-US", {
        year: "numeric",
        month: "short",
        day: "numeric",
      }),
      address: {
        fullName: order.customer_name,
        email: order.customer_email,
        phone: addr.phone || "",
        street: addr.line1 || "",
        city: addr.city || "",
        country: addr.country || "",
        postal: addr.postal_code || "",
      },
      subtotal: order.subtotal,
      shipping: order.shipping,
      total: order.total,
      payment: order.payment_status || `Paid (${order.payment_method})`,
      children,
    };
  }

  let resolveReady;
  const bridge = {
    enabled: false,
    base: window.FABRIX_API_BASE || (sameOriginApi ? "" : `http://127.0.0.1:${apiPort}`),
    catalogLoaded: false,
    ready: new Promise((resolve) => {
      resolveReady = resolve;
    }),

    token() {
      return nativeGet(TOKEN_KEY) || "";
    },
    setToken(token) {
      nativeSet(TOKEN_KEY, token);
    },
    clearToken() {
      nativeRemove(TOKEN_KEY);
      nativeRemove(USER_KEY);
    },
    online() {
      return Boolean(this.enabled && this.token());
    },

    async request(path, options = {}) {
      const { method = "GET", body, auth = true, full = false, headers = {} } = options;
      const url = full ? `${this.base}${path}` : `${this.base}/api/v1${path}`;
      const requestHeaders = { ...headers };
      const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
      if (body !== undefined && !isFormData) requestHeaders["Content-Type"] = "application/json";
      if (auth && this.token()) requestHeaders.Authorization = `Bearer ${this.token()}`;
      const response = await fetch(url, {
        method,
        headers: requestHeaders,
        body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
      });
      const text = await response.text();
      let data = null;
      try {
        data = text ? JSON.parse(text) : null;
      } catch {
        data = text;
      }
      if (!response.ok) {
        const detail = data && data.detail ? data.detail : `Request failed (${response.status})`;
        const error = new Error(typeof detail === "string" ? detail : "Request failed");
        error.status = response.status;
        error.data = data;
        throw error;
      }
      return data;
    },

    async login(payload) {
      const result = await this.request("/auth/login", {
        method: "POST",
        body: payload,
        auth: false,
      });
      this.setToken(result.access_token);
      storage.set(USER_KEY, JSON.stringify(result.user));
      return result;
    },
    async register(payload) {
      const result = await this.request("/auth/register", {
        method: "POST",
        body: payload,
        auth: false,
      });
      this.setToken(result.access_token);
      storage.set(USER_KEY, JSON.stringify(result.user));
      return result;
    },
    async logout() {
      try {
        await this.request("/auth/logout", { method: "POST" });
      } catch {
        /* JWT logout is client-side; ignore offline failures. */
      }
      this.clearToken();
    },

    async loadCatalog() {
      const data = await this.request("/products?page_size=100", { auth: false });
      const catalog = catalogArray();
      if (!catalog) return;
      const mapped = data.items.map(mapProduct);
      mapped.forEach((product) => {
        const index = catalog.findIndex((item) => item.id === product.id);
        if (index >= 0) catalog[index] = product;
        else catalog.push(product);
      });
      this.catalogLoaded = true;
      window.dispatchEvent(new CustomEvent("fabrix:catalog", { detail: catalog }));
    },

    async migrateLocalState() {
      const localCart = read("fabrix-cart", {});
      const entries = Object.entries(localCart || {})
        .map(([product_id, quantity]) => ({ product_id: Number(product_id), quantity: Number(quantity) }))
        .filter((item) => Number.isInteger(item.product_id) && item.quantity > 0);
      if (entries.length) {
        try {
          await this.request("/cart/sync", { method: "POST", body: { items: entries } });
        } catch (error) {
          trackingWarning("initial cart synchronization", error);
        }
      }
      const favorites = read("fabrix-favorites", []);
      if (Array.isArray(favorites)) {
        for (const id of favorites) {
          try {
            await this.request(`/favorites/${Number(id)}`, { method: "POST" });
          } catch (error) {
            trackingWarning("initial favorite synchronization", error);
          }
        }
      }
    },

    async hydrate() {
      if (!this.token()) return false;
      let user;
      try {
        user = await this.request("/auth/me");
      } catch (error) {
        if (error.status === 401) this.clearToken();
        return false;
      }
      storage.set(USER_KEY, JSON.stringify(user));

      const isAdmin = user.role === "admin";
      const canSell = Boolean(user.can_sell) && !isAdmin;
      const tasks = {
        cart: this.request("/cart"),
        favorites: this.request("/favorites/ids"),
        orders: this.request("/orders"),
        addresses: this.request("/users/me/addresses"),
        notifications: this.request("/users/me/notifications"),
        store: user.role === "artisan" ? this.request("/seller/store") : Promise.resolve(null),
        drafts: user.role === "artisan" ? this.request("/products/mine") : Promise.resolve([]),
        sellerOrders: canSell ? this.request("/orders/seller/orders") : Promise.resolve([]),
        reviews: this.request("/reviews/mine"),
        sellerReviews: user.role === "artisan" ? this.request("/reviews/seller") : Promise.resolve([]),
      };
      if (isAdmin) {
        tasks.adminStores = this.request("/admin/stores");
        tasks.adminUsers = this.request("/admin/users");
        tasks.adminProducts = this.request("/admin/products");
        tasks.adminSellerOrders = this.request("/admin/seller-orders");
        tasks.adminOrders = this.request("/orders/admin/orders");
        tasks.reports = this.request("/admin/reviews/reports");
        tasks.auditLogs = this.request("/admin/audit");
        tasks.stats = this.request("/admin/stats");
      }
      const keys = Object.keys(tasks);
      const settled = await Promise.allSettled(keys.map((key) => tasks[key]));
      const value = (key, fallback) => {
        const index = keys.indexOf(key);
        return index >= 0 && settled[index].status === "fulfilled" ? settled[index].value : fallback;
      };

      const cart = value("cart", { items: [] });
      const favorites = value("favorites", { ids: [] });
      const orders = value("orders", { items: [] });
      const addresses = value("addresses", []);
      const notifications = value("notifications", { items: [] });
      const store = value("store", null);
      const drafts = value("drafts", []);
      const reviews = value("reviews", []);
      const sellerReviews = value("sellerReviews", []);

      storage.set(
        "fabrix-cart",
        JSON.stringify(
          (cart.items || []).reduce((acc, item) => {
            acc[item.product_id] = item.quantity;
            return acc;
          }, {})
        )
      );
      storage.set("fabrix-favorites", JSON.stringify(favorites.ids || []));

      const mapStore = (row) => ({
        id: row.id,
        name: row.name,
        story: row.story,
        state: row.state,
        notes: row.notes || "",
        craft: row.craft,
        location: row.location || "",
        ownerName: row.owner_name || "",
        ownerEmail: row.owner_email || "",
        submittedAt: row.submitted_at || null,
        approvedAt: row.approved_at || null,
      });
      const mapDraft = (product) => ({
        id: product.id,
        name: product.name,
        artisan: product.artisan || "",
        studio: product.studio || "",
        description: product.description || "",
        category: product.category,
        material: product.material || "Handmade material",
        price: product.price,
        stock: product.stock,
        reserved_stock: product.reserved_stock || 0,
        state: product.status,
        image: product.image || "",
        images: product.images || [],
        cloudinary_url: product.cloudinary_url || null,
      });
      const mapReport = (report) => ({
        id: report.id,
        reviewId: report.review_id,
        reason: report.reason,
        status: report.status,
        reviewMessage: report.review_message || "",
        reviewRating: report.review_rating || null,
        productName: report.product_name || "",
        reviewerName: report.reviewer_name || "",
      });

      this.hydrated = {
        user: {
          ...user,
          name: user.full_name,
          canShop: user.can_shop,
          canSell: user.can_sell,
        },
        cart,
        favorites: favorites.ids || [],
        orders: (orders.items || []).map((order) => mapOrder(order, user.email)),
        reviews: (reviews || []).map((review) => ({
          key: `api-${review.id}`,
          productId: review.product_id,
          itemId: review.order_item_id,
          rating: review.rating,
          message: review.message,
          author: review.author,
        })),
        sellerReviews: sellerReviews || [],
        addresses: (addresses || []).map(mapAddress),
        notifications: (notifications.items || []).map((item) => ({
          id: item.id,
          message: item.message,
          when: new Date(item.created_at).toLocaleDateString("en-US", {
            year: "numeric",
            month: "short",
            day: "numeric",
          }),
        })),
        store: store
          ? mapStore(store)
          : { name: "Your Handmade Studio", story: "", state: "Draft", notes: "" },
        drafts: (drafts || []).map(mapDraft),
        reports: (value("reports", { items: [] }).items || []).map(mapReport),
        sellerOrders: (value("sellerOrders", []) || []).map((child) => ({
          id: child.seller_order_number,
          maker: child.seller_name,
          status: child.status,
          subtotal: child.subtotal,
          shipping: child.shipping,
          total: child.total,
          orderNumber: child.order_number || "",
          customerName: child.customer_name || "",
          customerEmail: child.customer_email || "",
          lines: (child.items || []).map((item) => ({
            id: item.id,
            productId: item.product_id,
            name: item.name,
            price: item.unit_price,
            qty: item.quantity,
          })),
        })),
        adminStores: (value("adminStores", []) || []).map(mapStore),
        adminProducts: (value("adminProducts", []) || []).map(mapDraft),
        adminSellerOrders: (value("adminSellerOrders", []) || []).map((child) => ({
          id: child.seller_order_number,
          maker: child.seller_name,
          status: child.status,
          subtotal: child.subtotal,
          shipping: child.shipping,
          total: child.total,
          orderNumber: child.order_number || "",
          customerName: child.customer_name || "",
          customerEmail: child.customer_email || "",
          lines: (child.items || []).map((item) => ({
            id: item.id,
            productId: item.product_id,
            name: item.name,
            price: item.unit_price,
            qty: item.quantity,
          })),
        })),
        adminOrders: value("adminOrders", { items: [] }).items || [],
        adminUsers: value("adminUsers", []) || [],
        auditLogs: value("auditLogs", { items: [] }).items || [],
        stats: value("stats", null),
        personalization: Boolean(user.personalization),
        consent: Boolean(user.consent),
      };
      this.dispatchHydrated();
      return this.hydrated;
    },

    dispatchHydrated() {
      window.dispatchEvent(new CustomEvent("fabrix:hydrated", { detail: this.hydrated }));
    },

    async hydrateState(state) {
      const data = await this.hydrate();
      if (!data) return state;
      Object.assign(state, data);
      return state;
    },

    async checkout(payload) {
      const order = await this.request("/orders/checkout", { method: "POST", body: payload });
      return mapOrder(order, payload.address.email);
    },

    async event(productId, eventType, eventId) {
      if (!this.enabled || !productId) return;
      await this.request("/recommendations/events", {
        method: "POST",
        body: { product_id: Number(productId), event_type: eventType, event_id: eventId },
      }).catch(() => null);
    },
  };

  function nativeRemove(key) {
    localStorage.removeItem(key);
  }

  async function syncFavorites(value, beforeValue) {
    let after = [];
    let before = [];
    try {
      after = JSON.parse(value);
      before = JSON.parse(beforeValue || "[]");
    } catch {
      return;
    }
    if (!Array.isArray(after) || !Array.isArray(before)) return;
    const added = after.filter((id) => !before.includes(id));
    const removed = before.filter((id) => !after.includes(id));
    for (const id of added) {
      try {
        await bridge.request(`/favorites/${Number(id)}`, { method: "POST" });
        await bridge.event(
          id,
          "FAVORITE_ADD",
          `fav-${Date.now()}-${id}-${Math.random().toString(36).slice(2, 7)}`
        );
      } catch (error) {
        trackingWarning("favorite add", error);
      }
    }
    for (const id of removed) {
      try {
        await bridge.request(`/favorites/${Number(id)}`, { method: "DELETE" });
      } catch (error) {
        trackingWarning("favorite removal", error);
      }
    }
  }

  function scheduleCartSync(value, beforeValue) {
    clearTimeout(cartTimer);
    cartTimer = setTimeout(async () => {
      let parsed;
      let before = {};
      try {
        parsed = JSON.parse(value);
        before = JSON.parse(beforeValue || "{}") || {};
      } catch {
        return;
      }
      const items = Object.entries(parsed || {})
        .map(([product_id, quantity]) => ({ product_id: Number(product_id), quantity: Number(quantity) }))
        .filter((item) => Number.isInteger(item.product_id) && item.quantity > 0);
      try {
        await bridge.request("/cart/sync", { method: "POST", body: { items } });
      } catch (error) {
        trackingWarning("cart synchronization", error);
        return;
      }
      const added = items.filter((item) => !Number(before[item.product_id]));
      for (const item of added) {
        try {
          await bridge.event(
            item.product_id,
            "CART_ADD",
            `cart-${Date.now()}-${item.product_id}-${Math.random().toString(36).slice(2, 7)}`
          );
        } catch (error) {
          trackingWarning("cart add", error);
        }
      }
    }, 250);
  }

  localStorage.setItem = function (key, value) {
    const previous = nativeGet(key);
    nativeSet(key, value);
    if (suppressWriteThrough || !bridge.enabled || !bridge.token()) return;
    if (key === "fabrix-favorites") syncFavorites(value, previous);
    if (key === "fabrix-cart") scheduleCartSync(value, previous);
  };

  async function init() {
    try {
      if (!sameOriginApi && !optedIn) return;
      await bridge.request("/health", { auth: false, full: true });
      bridge.enabled = true;
      nativeSet(ENABLED_KEY, "1");
      await bridge.loadCatalog();
      if (bridge.token()) await bridge.hydrate();
    } catch (error) {
      trackingWarning("API initialization", error);
      bridge.enabled = false;
    } finally {
      document.documentElement.dataset.fabrixApi = bridge.enabled ? "online" : "offline";
      resolveReady(bridge.enabled);
    }
  }

  window.FabrixAPI = bridge;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
})();
