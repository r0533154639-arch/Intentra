#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT="intentra-515018"
REGION="me-west1"
DOMAIN="intentra-app.com"
WWW_DOMAIN="www.intentra-app.com"
DNS_ZONE="intentra-app-com"

IP_NAME="intentra-lb-ip"
WEB_NEG="intentra-web-neg"
API_NEG="intentra-api-neg"
WEB_BACKEND="intentra-web-backend"
API_BACKEND="intentra-api-backend"
HTTPS_URL_MAP="intentra-url-map"
REDIRECT_URL_MAP="intentra-http-redirect"
CERT="intentra-app-cert"
HTTPS_PROXY="intentra-https-proxy"
HTTP_PROXY="intentra-http-proxy"
HTTPS_RULE="intentra-https-fr"
HTTP_RULE="intentra-http-fr"

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

is_not_found_error() {
  grep -Eqi 'NOT_FOUND|does not exist|was not found|not found|(^|[^0-9])404([^0-9]|$)' <<<"$1"
}

gcloud_run() {
  local output status
  if output=$(gcloud "$@" 2>&1); then
    if [[ -n "$output" ]]; then
      printf '%s\n' "$output"
    fi
  else
    status=$?
    printf 'ERROR: gcloud %s failed (exit %s):\n%s\n' "$*" "$status" "$output" >&2
    exit "$status"
  fi
}

describe_existing() {
  local output status
  if output=$(gcloud "$@" 2>&1); then
    RESOURCE_JSON="$output"
    return 0
  else
    status=$?
  fi

  if is_not_found_error "$output"; then
    RESOURCE_JSON=""
    return 1
  fi

  printf 'ERROR: unable to inspect with gcloud %s (exit %s):\n%s\n' \
    "$*" "$status" "$output" >&2
  exit "$status"
}

assert_api_enabled() {
  local apis
  apis=$(gcloud_run services list --enabled --project="$PROJECT" \
    --filter="config.name=compute.googleapis.com" --format="value(config.name)")
  [[ "$apis" == *"compute.googleapis.com"* ]] ||
    fail "compute.googleapis.com is not enabled in $PROJECT"

  apis=$(gcloud_run services list --enabled --project="$PROJECT" \
    --filter="config.name=dns.googleapis.com" --format="value(config.name)")
  [[ "$apis" == *"dns.googleapis.com"* ]] ||
    fail "dns.googleapis.com is not enabled in $PROJECT"
}

require_prerequisites() {
  local state zone_name

  state=$(gcloud_run domains registrations describe "$DOMAIN" \
    --project="$PROJECT" --format="value(state)")
  [[ "$state" == "ACTIVE" ]] || fail "$DOMAIN is not ACTIVE (state: $state)"

  zone_name=$(gcloud_run dns managed-zones describe "$DNS_ZONE" \
    --project="$PROJECT" --format="value(dnsName)")
  [[ "$zone_name" == "$DOMAIN." ]] ||
    fail "DNS zone $DNS_ZONE does not serve $DOMAIN."

  gcloud_run compute network-endpoint-groups describe "$WEB_NEG" \
    --region="$REGION" --project="$PROJECT" --format="value(name)"
  gcloud_run compute network-endpoint-groups describe "$API_NEG" \
    --region="$REGION" --project="$PROJECT" --format="value(name)"
  gcloud_run compute backend-services describe "$WEB_BACKEND" \
    --global --project="$PROJECT" --format="value(name)"
  gcloud_run compute backend-services describe "$API_BACKEND" \
    --global --project="$PROJECT" --format="value(name)"
  gcloud_run compute url-maps describe "$HTTPS_URL_MAP" \
    --global --project="$PROJECT" --format="value(name)"
}

get_reserved_ip() {
  local address_json address
  address_json=$(gcloud_run compute addresses describe "$IP_NAME" \
    --global --project="$PROJECT" --format=json)
  address=$(python3 -c \
    'import json,sys; print(json.load(sys.stdin).get("address", ""))' \
    <<<"$address_json")
  [[ -n "$address" ]] || fail "Reserved address $IP_NAME has no IPv4 address"
  printf '%s' "$address"
}

ensure_certificate() {
  local domains
  if describe_existing compute ssl-certificates describe "$CERT" \
    --global --project="$PROJECT" --format=json; then
    domains=$(python3 -c \
      'import json,sys; print("\n".join(json.load(sys.stdin).get("managed",{}).get("domains",[])))' \
      <<<"$RESOURCE_JSON")
    grep -Fxq "$DOMAIN" <<<"$domains" &&
      grep -Fxq "$WWW_DOMAIN" <<<"$domains" ||
      fail "Existing certificate $CERT does not cover both requested hostnames; refusing to replace it"
    printf 'SKIP: certificate %s already exists with the requested hostnames\n' "$CERT"
  else
    gcloud_run compute ssl-certificates create "$CERT" \
      --domains="$DOMAIN,$WWW_DOMAIN" --global --project="$PROJECT" --quiet
  fi
}

ensure_https_proxy() {
  local proxy_map proxy_certs
  if describe_existing compute target-https-proxies describe "$HTTPS_PROXY" \
    --global --project="$PROJECT" --format=json; then
    proxy_map=$(python3 -c \
      'import json,sys; print(json.load(sys.stdin).get("urlMap", ""))' \
      <<<"$RESOURCE_JSON")
    proxy_certs=$(python3 -c \
      'import json,sys; print("\n".join(json.load(sys.stdin).get("sslCertificates", [])))' \
      <<<"$RESOURCE_JSON")
    [[ "$proxy_map" == *"/urlMaps/$HTTPS_URL_MAP" ]] ||
      fail "Existing proxy $HTTPS_PROXY uses a different URL map; refusing to modify it"
    [[ "$proxy_certs" == *"/sslCertificates/$CERT" ]] ||
      fail "Existing proxy $HTTPS_PROXY does not use $CERT; refusing to modify it"
    printf 'SKIP: HTTPS proxy %s already has the requested configuration\n' "$HTTPS_PROXY"
  else
    gcloud_run compute target-https-proxies create "$HTTPS_PROXY" \
      --url-map="$HTTPS_URL_MAP" --ssl-certificates="$CERT" --global \
      --project="$PROJECT" --quiet
  fi
}

ensure_redirect_map() {
  local redirect
  if describe_existing compute url-maps describe "$REDIRECT_URL_MAP" \
    --global --project="$PROJECT" --format=json; then
    redirect=$(python3 -c \
      'import json,sys; r=json.load(sys.stdin).get("defaultUrlRedirect",{}); print(str(r.get("httpsRedirect",False)).lower()+":"+r.get("redirectResponseCode",""))' \
      <<<"$RESOURCE_JSON")
    [[ "$redirect" == "true:MOVED_PERMANENTLY_DEFAULT" ]] ||
      fail "Existing map $REDIRECT_URL_MAP is not the expected HTTPS redirect; refusing to replace it"
    printf 'SKIP: redirect URL map %s already exists\n' "$REDIRECT_URL_MAP"
  else
    local yaml output status
    yaml=$(printf 'name: %s\ndefaultUrlRedirect:\n  redirectResponseCode: MOVED_PERMANENTLY_DEFAULT\n  httpsRedirect: true\n' \
      "$REDIRECT_URL_MAP")
    if output=$(printf '%s\n' "$yaml" | gcloud compute url-maps import \
      "$REDIRECT_URL_MAP" --global --project="$PROJECT" --quiet 2>&1); then
      [[ -z "$output" ]] || printf '%s\n' "$output"
    else
      status=$?
      printf 'ERROR: importing redirect URL map failed (exit %s):\n%s\n' \
        "$status" "$output" >&2
      exit "$status"
    fi
  fi
}

ensure_http_proxy() {
  local proxy_map
  if describe_existing compute target-http-proxies describe "$HTTP_PROXY" \
    --global --project="$PROJECT" --format=json; then
    proxy_map=$(python3 -c \
      'import json,sys; print(json.load(sys.stdin).get("urlMap", ""))' \
      <<<"$RESOURCE_JSON")
    [[ "$proxy_map" == *"/urlMaps/$REDIRECT_URL_MAP" ]] ||
      fail "Existing proxy $HTTP_PROXY uses a different URL map; refusing to modify it"
    printf 'SKIP: HTTP redirect proxy %s already exists\n' "$HTTP_PROXY"
  else
    gcloud_run compute target-http-proxies create "$HTTP_PROXY" \
      --url-map="$REDIRECT_URL_MAP" --global --project="$PROJECT" --quiet
  fi
}

ensure_forwarding_rule() {
  local name=$1 expected_target=$2 port=$3
  local ip target port_range scheme details

  if describe_existing compute forwarding-rules describe "$name" \
    --global --project="$PROJECT" --format=json; then
    details=$(python3 -c \
      'import json,sys; d=json.load(sys.stdin); print("\t".join([str(d.get("IPAddress","")),str(d.get("target","")),str(d.get("portRange","")),str(d.get("loadBalancingScheme",""))]))' \
      <<<"$RESOURCE_JSON")
    IFS=$'\t' read -r ip target port_range scheme <<<"$details"
    [[ "$ip" == "$LB_IP" ]] ||
      fail "Existing forwarding rule $name uses a different IP; refusing to modify it"
    [[ "$target" == *"/$expected_target" ]] ||
      fail "Existing forwarding rule $name targets a different proxy; refusing to modify it"
    [[ "$port_range" == "$port" || "$port_range" == "$port-$port" ]] ||
      fail "Existing forwarding rule $name uses a different port; refusing to modify it"
    [[ "$scheme" == "EXTERNAL_MANAGED" ]] ||
      fail "Existing forwarding rule $name has a different load-balancing scheme"
    printf 'SKIP: forwarding rule %s already has the requested configuration\n' "$name"
  elif [[ "$port" == "443" ]]; then
    gcloud_run compute forwarding-rules create "$name" \
      --load-balancing-scheme=EXTERNAL_MANAGED --network-tier=PREMIUM \
      --address="$IP_NAME" --target-https-proxy="$HTTPS_PROXY" \
      --global --ports=443 --project="$PROJECT" --quiet
  else
    gcloud_run compute forwarding-rules create "$name" \
      --load-balancing-scheme=EXTERNAL_MANAGED --network-tier=PREMIUM \
      --address="$IP_NAME" --target-http-proxy="$HTTP_PROXY" \
      --global --ports=80 --project="$PROJECT" --quiet
  fi
}

ensure_a_record() {
  local name=$1 existing_ip output status

  if output=$(gcloud dns record-sets describe "$name" --type=A \
    --zone="$DNS_ZONE" --project="$PROJECT" --format=json 2>&1); then
    existing_ip=$(python3 -c \
      'import json,sys; print(",".join(json.load(sys.stdin).get("rrdatas", [])))' \
      <<<"$output")
    [[ "$existing_ip" == "$LB_IP" ]] ||
      fail "Existing A record $name points elsewhere ($existing_ip); refusing to overwrite it"
    printf 'SKIP: A record %s already points to the reserved IP\n' "$name"
  else
    status=$?
    if is_not_found_error "$output"; then
      gcloud_run dns record-sets create "$name" --type=A --ttl=300 \
        --rrdatas="$LB_IP" --zone="$DNS_ZONE" --project="$PROJECT" --quiet
    else
      printf 'ERROR: unable to inspect A record %s (exit %s):\n%s\n' \
        "$name" "$status" "$output" >&2
      exit "$status"
    fi
  fi
}

printf 'Project: %s\n' "$PROJECT"
assert_api_enabled
require_prerequisites
LB_IP=$(get_reserved_ip)
printf 'Reserved IP: %s\n' "$LB_IP"

ensure_certificate
ensure_redirect_map
ensure_https_proxy
ensure_http_proxy
ensure_forwarding_rule "$HTTPS_RULE" "targetHttpsProxies/$HTTPS_PROXY" "443"
ensure_forwarding_rule "$HTTP_RULE" "targetHttpProxies/$HTTP_PROXY" "80"
ensure_a_record "$DOMAIN."
ensure_a_record "$WWW_DOMAIN."

CERT_STATUS=$(gcloud_run compute ssl-certificates describe "$CERT" \
  --global --project="$PROJECT" --format="value(managed.status)")
printf 'Initial managed certificate status: %s (not waiting for activation)\n' \
  "${CERT_STATUS:-unknown}"
printf 'Setup commands completed for %s and %s using %s\n' \
  "$DOMAIN" "$WWW_DOMAIN" "$LB_IP"
