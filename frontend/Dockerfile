# Build with node, serve with nginx (intentionally not hardened).
FROM node:20-alpine AS build
WORKDIR /app

COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .
ARG VITE_USER_API_URL=/api/users
ARG VITE_PRODUCT_API_URL=/api/products
ARG VITE_ORDER_API_URL=/api/orders
ARG VITE_PAYMENT_API_URL=/api/payments
ARG VITE_NOTIFICATION_API_URL=/api/notifications
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
