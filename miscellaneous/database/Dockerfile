# PostgreSQL with the FWMS schema baked in.
# schema.sql runs once, when the data volume is empty (first start only).
# Later additive changes are applied by the backend at startup
# (backend/app/db/schema_patches.py).
FROM postgres:16-alpine

RUN apk add --no-cache tzdata

ENV TZ=Asia/Karachi \
    PGTZ=Asia/Karachi

COPY schema.sql /docker-entrypoint-initdb.d/001_schema.sql
