(function () {
  function $(selector, root) {
    return (root || document).querySelector(selector);
  }

  function $all(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }

  function setStatus(el, state, text) {
    if (!el) return;
    el.className = "status " + state;
    el.textContent = text;
  }

  async function checkReady() {
    var el = $("#kc-status");
    if (!el) return;
    setStatus(el, "wait", "Checking Keycloak…");
    try {
      var health = await fetch("/keycloak-health/health/ready", { cache: "no-store" });
      var discoveryPath = el.getAttribute("data-discovery") || "/keycloak/realms/master/.well-known/openid-configuration";
      var discovery = await fetch(discoveryPath, { cache: "no-store" });
      if (health.ok && discovery.ok) {
        setStatus(el, "ok", "Keycloak is ready");
      } else {
        setStatus(el, "bad", "Keycloak is not ready yet");
      }
    } catch (err) {
      setStatus(el, "bad", "Keycloak is not reachable");
    }
  }

  function copyText(text, button) {
    function done() {
      var old = button.textContent;
      button.textContent = "Copied";
      setTimeout(function () { button.textContent = old; }, 1200);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text);
        done();
      });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  function fallbackCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    document.body.removeChild(area);
  }

  function bindCopyButtons() {
    $all("[data-copy]").forEach(function (button) {
      button.addEventListener("click", function () {
        var target = button.getAttribute("data-copy");
        var node = target ? document.querySelector(target) : button.previousElementSibling;
        var text = node ? (node.innerText || node.textContent || "") : "";
        copyText(text.trim(), button);
      });
    });
    $all("[data-copy-text]").forEach(function (button) {
      button.addEventListener("click", function () {
        copyText(button.getAttribute("data-copy-text") || "", button);
      });
    });
  }

  function b64url(bytes) {
    var str = "";
    bytes.forEach(function (b) { str += String.fromCharCode(b); });
    return btoa(str).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
  }

  function randomVerifier() {
    var bytes = new Uint8Array(32);
    crypto.getRandomValues(bytes);
    return b64url(bytes);
  }

  async function challengeS256(verifier) {
    var data = new TextEncoder().encode(verifier);
    var digest = await crypto.subtle.digest("SHA-256", data);
    return b64url(new Uint8Array(digest));
  }

  function bindLoginButtons() {
    $all("[data-login]").forEach(function (button) {
      button.addEventListener("click", async function () {
        var auth = button.getAttribute("data-auth");
        var clientId = button.getAttribute("data-client-id");
        var redirect = button.getAttribute("data-redirect");
        var realm = button.getAttribute("data-realm");
        var token = button.getAttribute("data-token");
        var verifier = randomVerifier();
        var challenge = await challengeS256(verifier);
        var state = randomVerifier();
        sessionStorage.setItem("kcdev.pkce", JSON.stringify({
          verifier: verifier,
          clientId: clientId,
          redirect: redirect,
          realm: realm,
          token: token,
          state: state
        }));
        var url = new URL(auth);
        url.searchParams.set("client_id", clientId);
        url.searchParams.set("redirect_uri", redirect);
        url.searchParams.set("response_type", "code");
        url.searchParams.set("scope", "openid profile email");
        url.searchParams.set("state", state);
        url.searchParams.set("code_challenge", challenge);
        url.searchParams.set("code_challenge_method", "S256");
        window.location.href = url.toString();
      });
    });
  }

  function decodeJwt(token) {
    if (!token) return null;
    var parts = token.split(".");
    if (parts.length < 2) return null;
    var payload = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    while (payload.length % 4) payload += "=";
    try {
      return JSON.parse(decodeURIComponent(escape(atob(payload))));
    } catch (err) {
      return { error: "Could not decode token payload" };
    }
  }

  function show(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  }

  async function handleCallback() {
    var root = $("#callback-root");
    if (!root) return;
    var params = new URLSearchParams(window.location.search);
    var error = params.get("error");
    if (error) {
      show("callback-status", error + ": " + (params.get("error_description") || ""));
      return;
    }
    var code = params.get("code");
    var state = params.get("state");
    var stored = {};
    try { stored = JSON.parse(sessionStorage.getItem("kcdev.pkce") || "{}"); } catch (err) { stored = {}; }
    if (!code) {
      show("callback-status", "No authorization code in the callback URL.");
      return;
    }
    if (!stored.verifier || stored.state !== state) {
      show("callback-status", "PKCE state or verifier is missing. Start the login from a realm page.");
      return;
    }
    show("callback-status", "Exchanging authorization code…");
    var body = new URLSearchParams();
    body.set("grant_type", "authorization_code");
    body.set("client_id", stored.clientId);
    body.set("code", code);
    body.set("redirect_uri", stored.redirect);
    body.set("code_verifier", stored.verifier);
    try {
      var response = await fetch(stored.token, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: body.toString()
      });
      var json = await response.json();
      if (!response.ok) {
        show("callback-status", "Token request failed");
        show("token-raw", json);
        return;
      }
      show("callback-status", "Login succeeded for realm " + stored.realm + ".");
      show("access-token", json.access_token || "");
      show("id-token", json.id_token || "");
      show("refresh-token", json.refresh_token || "");
      show("access-decoded", decodeJwt(json.access_token));
      show("id-decoded", decodeJwt(json.id_token));
      show("token-raw", json);
      sessionStorage.removeItem("kcdev.pkce");
    } catch (err) {
      show("callback-status", "Token request failed: " + err);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    bindCopyButtons();
    bindLoginButtons();
    handleCallback();
    checkReady();
    setInterval(checkReady, 8000);
  });
})();
