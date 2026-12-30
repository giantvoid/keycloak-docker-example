# Optimized Keycloak image for this development stack.
# Health endpoints are a build-time option, so they are enabled here.
FROM quay.io/keycloak/keycloak:26.8.4

ENV KC_DB=postgres
ENV KC_HEALTH_ENABLED=true

RUN /opt/keycloak/bin/kc.sh build
