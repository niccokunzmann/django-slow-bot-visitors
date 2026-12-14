// The puzzle of django-waf (its proof of work): find a number whose SHA-256 of the token and the
// number starts with `difficulty` zero bits, send it to django-waf and load the page.
// It does what the script of django-waf's own challenge.html does; the texts come from the page.
(function () {
  "use strict";

  var K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];

  // SHA-256 without promises, so that the loop tries millions of numbers a second
  function sha256(message) {
    var bytes = new TextEncoder().encode(message);
    var H = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    var bitLength = bytes.length * 8;
    var withOne = bytes.length + 1;
    var padding = ((withOne + 8 + 63) & ~63) - withOne - 8;
    var total = withOne + padding + 8;
    var buffer = new Uint8Array(total);
    buffer.set(bytes, 0);
    buffer[bytes.length] = 0x80;
    var view = new DataView(buffer.buffer);
    view.setUint32(total - 8, Math.floor(bitLength / 0x100000000), false);
    view.setUint32(total - 4, bitLength >>> 0, false);
    var w = new Int32Array(64);
    for (var offset = 0; offset < total; offset += 64) {
      var i;
      for (i = 0; i < 16; i++) w[i] = view.getInt32(offset + i * 4, false);
      for (i = 16; i < 64; i++) {
        var x = w[i - 15], y = w[i - 2];
        var s0 = ((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3);
        var s1 = ((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
      }
      var a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
      for (i = 0; i < 64; i++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var t1 = (h + S1 + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var t2 = (S0 + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      H[0] = (H[0] + a) | 0; H[1] = (H[1] + b) | 0; H[2] = (H[2] + c) | 0; H[3] = (H[3] + d) | 0;
      H[4] = (H[4] + e) | 0; H[5] = (H[5] + f) | 0; H[6] = (H[6] + g) | 0; H[7] = (H[7] + h) | 0;
    }
    var out = new Uint8Array(32);
    var outView = new DataView(out.buffer);
    for (var j = 0; j < 8; j++) outView.setInt32(j * 4, H[j], false);
    return out;
  }

  function zeroBits(hash, bits) {
    var full = bits >>> 3, rest = bits & 7;
    for (var i = 0; i < full; i++) if (hash[i] !== 0) return false;
    return rest === 0 || (hash[full] & ((0xff << (8 - rest)) & 0xff)) === 0;
  }

  function start() {
    var page = document.getElementById("challenge");
    var status = document.getElementById("status");
    var progress = document.getElementById("progress");
    var token = page.dataset.token;
    var difficulty = parseInt(page.dataset.difficulty, 10);
    var expected = Math.pow(2, difficulty);
    var nonce = 0;

    document.getElementById("without-javascript").hidden = true;
    status.hidden = false;
    progress.hidden = false;

    function problem(text) {
      status.textContent = text;
      status.className = "problem";
    }

    async function send(solution) {
      var response;
      try {
        response = await fetch(page.dataset.post, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token: token, nonce: solution, next: page.dataset.next }),
          redirect: "manual"
        });
      } catch (error) {
        problem(page.dataset.network);
        return;
      }
      if (response.ok || response.type === "opaqueredirect" || response.status === 302) {
        status.textContent = page.dataset.verified;
        window.location.href = page.dataset.next;
        return;
      }
      var data = null;
      try { data = await response.json(); } catch (error) { data = null; }
      if (data && data.new_token) {  // django-waf asks again with a new token
        token = data.new_token;
        nonce = 0;
        solve();
      } else {
        problem(page.dataset.failed);
      }
    }

    async function solve() {
      while (true) {
        if (zeroBits(sha256(token + nonce.toString()), difficulty)) {
          progress.value = 100;
          await send(nonce.toString());
          return;
        }
        nonce++;
        if (nonce > expected * 64) {
          problem(page.dataset.failed);
          return;
        }
        if (nonce % 2000 === 0) {  // let the browser show the progress
          progress.value = Math.min(99, (100 * nonce) / expected);
          await new Promise(function (resolve) { setTimeout(resolve, 0); });
        }
      }
    }

    if (typeof TextEncoder === "undefined" || typeof fetch === "undefined") {
      problem(page.dataset.unsupported);
      return;
    }
    solve();
  }

  document.addEventListener("DOMContentLoaded", start);
})();
