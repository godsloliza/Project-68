# node:24-alpine
FROM node@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS build
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# alpine:3.24 ใช้ nginx ของ Alpine โดยตรง เพราะ image ของ nginx ล็อกรุ่นไว้ จึงไม่ได้รับแพตช์จาก apk upgrade
FROM alpine@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
RUN apk upgrade --no-cache && apk add --no-cache "nginx>=1.30.7" && rm -rf /etc/nginx/http.d
COPY deploy/nginx-main.conf /etc/nginx/nginx.conf
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
USER nginx
CMD ["nginx", "-e", "/dev/stderr", "-g", "daemon off;"]
