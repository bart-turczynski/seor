# OSS Index advisories against curl and openssl

The shared libcurl facts behind the fleet's OSS Index allow-list rows for the R
package `curl`, recorded once (SEOR-syhraigk), and the OpenSSL facts behind
seor's row for the R package `openssl` (#20). It is a living reference, not an
ADR or a spec: it changes when an advisory or R's curl changes.

Each fleet repository's `tests/testthat/helper-security.R` cites a section here
by its anchor (`libcurl facts: seor design/oss-index-advisories.md#cve-…`).
What stays in the row:

- its own `id`, `package`, `version_seen` and `review` fields, which the
  validator requires;
- the argument for its own package's callers: which route reaches curl in that
  repository's audited closure, and why that route cannot reach the flaw.

A repository adds a row only once its own audit reports the advisory (rule B
in each helper fails a row nobody reports; `fleet-standard.md`, "The audits,
in `deep-check`"). So row sets may differ between repositories, and a section
here may have no citing row in some of them. On 2026-12-13 ssrfr's and
sitemapr's rows for the two newest advisories cite curl.se instead of the
sections here, which were written after them.

A row for an advisory that Sonatype reports only from some curl version on
carries an optional field, `reported_from`: the first version of the package it
is reported on. Below that version the row is left out before rules A and B
run, so it is neither stale nor an excuse there; from it on it is an ordinary
row. Set it only from a measurement on both sides of the boundary. ssrfr has
had it since 2026-12-13 (SSRF-oovzvmsz), and sitemapr and seor take it from
there (SITE-ttfaegim, SEOR-oeegnaak).

A row may also carry `reported_until`: the last version of the package it is
reported on. Above that version the row is left out too, so a library past
the boundary does not fail it as stale while another place still audits a
version inside it. Same measurement rule. seor added it for CVE-2026-77696
(#20), which Sonatype reports on one openssl version only.

The shared review date is 2027-03-01: seor renewed its rows to it on
2026-12-01 (SEOR-tlbsijdr), and ssrfr, sitemapr and robotstxtr on 2026-12-02
(SEOR-evkkeznp). The review re-reads
this file once, then each repository's rows only where its own callers
changed.

The last section, CVE-2026-77696, is about the R package `openssl`, not curl.
It stands apart: the shared points below are about curl, and it carries its
own.

## What every section shares

- OSS Index matches the R package's version number against libcurl's affected
  ranges. Sonatype Guide reports, by installed curl (measured 2026-12-13,
  SSRF-oovzvmsz, SITE-ttfaegim and SEOR-oeegnaak):

  | Installed curl | First six and CVE-2026-111482 | CVE-2026-87863 | CVE-2026-125700 |
  |---|---|---|---|
  | 8.1.0 (CRAN, 2026-10-14) | reported | not reported | not reported |
  | 8.2.0 (CRAN, 2026-11-23) | reported | reported | not reported |
  | 8.3.0 (CRAN, 2026-12-11, its current release) | reported | reported | reported |

  So no available version clears the first six or CVE-2026-111482, and CRAN's
  current release clears none of the nine. A newer system libcurl would not
  clear any either: only a new CRAN curl can.
- The curl an audit reads differs by place. CI's `security-audit` job installs
  from the CRAN snapshot its fleet-ci image froze (2026-10-28, which serves
  curl 8.1.0), and moves only with the fleet-ci pin; a developer's library may
  hold CRAN's current release.
- libcurl itself fixes the first six by 8.23.0 (curl.se/docs/CVE-<id>.json,
  read 2026-10-31: fixed in 8.19.0, 8.22.0 or 8.23.0), and CVE-2026-87863 in
  8.23.0. The per-CVE fixed-in version of the first six was not recorded.
  CVE-2026-111482 and CVE-2026-125700 are fixed in 8.24.0.
- What actually runs is the libcurl the package links: the Windows and macOS
  CRAN binaries bundle one with CVE backports (curl 8.1.0's NEWS: "update to
  libcurl 8.14.20261014 (mainly CVE backports)"; 8.2.0's NEWS names no libcurl
  update; 8.3.0's: "update to libcurl 8.14.20261209 (2 new CVE backports)",
  without naming the two); on Linux, and in a build from source, it is the
  system's. So a row is OSS Index's attribution, and each row argues
  reachability.
- `version_seen` is 8.3.0 on every row in ssrfr, sitemapr and seor
  (2026-12-13), after a re-read against curl 8.3.0. robotstxtr's rows are
  tracked in its own repository.

## CVE-2026-18924

- **Weakness:** CWE-416, use-after-free on HTTP/2 server push over a shared
  connection handle. CVSS 9.1. Published 2026-09-06.
- **Affected:** a libcurl range covering curl 8.1.0.
- **Prerequisites:** server push enabled, which needs a push callback
  (`CURLMOPT_PUSHFUNCTION`), over HTTP/2.
- **Why R's curl cannot reach it:** `curl::curl_options()` exposes no option
  matching `push`, and `curl::multi_set()` takes only `total_con`,
  `host_con`, `max_streams`, `multiplex` and `pool`. `CURLMOPT_PUSHFUNCTION`
  is not settable, so no R caller can enable server push.
- **Re-check:** those two calls against the installed curl.
- **Review:** 2027-03-01.

## CVE-2026-3783

- **Weakness:** CWE-522, an OAuth2 bearer token leaked to a redirect target
  when `.netrc` carries a matching (machine or default) entry. CVSS 6.9.
- **Affected:** a libcurl range covering curl 8.1.0.
- **Prerequisites:** libcurl's own redirect following
  (`followlocation`), a bearer token, and a `.netrc` entry that libcurl reads.
- **Why R's curl cannot reach it:** it can. The leak is inside libcurl's
  redirect following, so each row argues from its callers: whether they turn
  off `followlocation`, send a bearer token, or turn off `netrc`.
- **Re-check:** each caller's request builder.
- **Review:** 2027-03-01.

## CVE-2026-86410

- **Weakness:** CWE-297, a redirect to SFTP or SCP skips SSH host
  verification: the curl command-line tool sets its SSH host verification
  options only for a direct SFTP or SCP transfer, not for one reached by a
  redirect. CVSS 5.1. Published 2026-10-14.
- **Affected:** the range OSS Index attributes covers curl 8.1.0. curl.se:
  only the command-line tool is affected, not libcurl.
- **Prerequisites:** running the curl command-line tool.
- **Why R's curl cannot reach it:** R links only libcurl. A caller reaches
  the flaw only by shelling out to a curl binary.
- **Re-check:** that curl.se still places the flaw in the tool alone, and that
  no caller runs the curl tool (`system2()` or processx calls to curl).
- **Review:** 2027-03-01.

## CVE-2026-86414

- **Weakness:** CWE-201, an HTTP proxy answering a CONNECT with 401 instead
  of 407 makes libcurl send the origin's credentials set through libcurl (a
  Basic password through `CURLOPT_USERPWD`, or a Negotiate ticket) to the
  proxy. CVSS 6.5. Published 2026-10-14.
- **Affected:** a libcurl range covering curl 8.1.0.
- **Prerequisites:** libcurl-level origin credentials and a proxy that is
  itself hostile.
- **Why R's curl cannot reach it:** it can. An `Authorization` header set as a
  plain header (httr2's basic and bearer auth) is not libcurl's
  `CURLOPT_USERPWD`, and libcurl keeps custom headers off the CONNECT request;
  credentials set through libcurl options, or from `.netrc`, are exposed. Each
  row argues from its callers: auth options, `netrc`, URL userinfo and proxy
  settings.
- **Re-check:** that httr2 still applies basic auth as a header, and each
  caller's auth, `netrc` and proxy options.
- **Review:** 2027-03-01.

## CVE-2026-87864

- **Weakness:** CWE-130: in an (authenticated) IMAP APPEND with
  `CURLOPT_CRLF` set, curl advertises the raw byte count in the literal but
  sends the CRLF-expanded data, so the excess runs as pipelined IMAP
  commands. CVSS 3.7 (robotstxtr's copy: severity Low). Published 2026-10-14.
- **Affected:** a libcurl range covering curl 8.1.0.
- **Prerequisites:** an IMAP upload and `crlf` set.
- **Why R's curl cannot reach it:** it can, if a caller sets both. Each row
  argues from its callers: whether they upload, set `crlf`, or can reach an
  `imap://` URL at all.
- **Re-check:** each caller for upload and `crlf` options, hooks that let its
  own callers set them, and the schemes it admits.
- **Review:** 2027-03-01.

## CVE-2026-87865

- **Weakness:** CWE-295: libcurl built on libssh2, with a hashed
  `known_hosts` file, can report a host-key mismatch as a missing key to a
  `CURLOPT_SSH_KEYFUNCTION` callback, which then accepts it. SFTP and SCP
  only. CVSS 6.9. Published 2026-10-14.
- **Affected:** a libcurl range covering curl 8.1.0.
- **Prerequisites:** an SFTP or SCP transfer and an SSH key callback.
- **Why R's curl cannot reach it:** the callback cannot be installed from R:
  curl 8.1.0's `handle_setopt()` rejects `ssh_keyfunction` as an unsupported
  option type (8.2.0's and 8.3.0's too, checked 2026-12-13), so no caller, nor a hook a
  caller supplies, can set it.
- **Re-check:** that rejection, against the installed curl.
- **Review:** 2027-03-01.

## CVE-2026-87863

- **Weakness:** "HSTS response erases persisted entries". An HTTPS origin
  sends an HSTS `max-age` the parser accepts but whose absolute expiry, on a
  64-bit system, overflows the calendar time structure when the cache is
  saved. The save truncates the HSTS cache file before writing its temporary
  replacement, then deletes the replacement when serialization fails, leaving
  the file empty or partial; the error is ignored, so the transfer still
  succeeds. The loss is of earlier HSTS entries (so a later plain `http://`
  request to a host they listed is no longer upgraded); the advisory
  describes nothing sent or disclosed (this file's reading), though curl.se
  labels it CWE-201. Severity Low; curl.se gives no
  CVSS score. Published 2026-10-14 (curl.se/docs/CVE-2026-87863.html and
  .json, read 2026-12-01).
- **Affected:** libcurl and the curl tool from 8.2.0 through 8.22.0, fixed in
  8.23.0; the 8.14, 8.16 and 8.20 branches are fixed in 8.14.3, 8.16.2 and
  8.20.2 (the .json's ranges). Sonatype Guide reports it on the R package's
  8.2.0 but not on 8.1.0 (SEOR-evkkeznp): read as a version-number match,
  the R package's 8.2.0 is the first number inside libcurl's range, though
  8.2.0 changed no libcurl relative to 8.1.0 (curl 8.2.0's NEWS names no
  libcurl update), so the report difference is a version-number match only.
  Whether the 8.14.20261014 libcurl the Windows and macOS binaries bundle
  carries the 8.14.3 fix is not confirmed. The libcurl actually linked
  differs by build: on this machine (2026-12-01) R curl 8.2.0, built from
  source on macOS, reports `curl_version()$version` "8.14.1-DEV", which is
  inside the affected range; a row must not read the linked libcurl as
  patched without checking that string. Sonatype's own report text was not
  read for this section.
- **Prerequisites:** HSTS persisted to a file, which libcurl does only when
  `CURLOPT_HSTS` names one; the default is no file, and the cache is written
  when the easy handle is closed (curl.se/libcurl/c/CURLOPT_HSTS.html). A
  hostile or compromised HTTPS origin the handle fetches from.
- **Why R's curl cannot reach it:** it can. R's curl exposes `hsts` (the file
  name) and `hsts_ctrl`, and `handle_setopt(h, hsts = <file>)` is accepted
  (curl 8.2.0, checked 2026-12-01). The callback route is closed:
  `hstswritefunction` is rejected as an unsupported option type (8.3.0's too,
  checked 2026-12-13). Each row
  argues from its callers: whether they set `hsts`, or pass caller-supplied
  handle options through to libcurl. httr2 sets no HSTS option (no `hsts` in
  its R sources, checked 2026-12-01); ssrfr lists `hsts` and `hsts_ctrl` among
  the options it never sets (`R/transport.R`).
- **Re-check:** that `hstswritefunction` stays unsupported, and each caller
  for `hsts` options and hooks that let its own callers set them.
- **Review:** 2027-03-01. seor, ssrfr, sitemapr and robotstxtr each cite
  this section (2026-12-02). No caller lets its own callers set `hsts`.
  sitemapr once did, through a `request_policy()` `tls` list and a prepare
  hook; it now fetches only through ssrfr, and `request_policy()` takes no
  curl option (checked 2026-12-13).

## CVE-2026-111482

- **Weakness:** CWE-187: libcurl built on libssh2 can match a `[host]:port`
  entry in the known hosts file against a longer URL hostname with the same
  prefix and port, and so pick the wrong host-key algorithm. The connection
  can then fail; the later host-key verification still checks the requested
  hostname, port and key. Severity Low; curl.se gives no CVSS score.
  Published 2026-12-09 (curl.se/docs/CVE-2026-111482.html and .json, read
  2026-12-13).
- **Affected:** libcurl and the curl tool from 7.69.0 through 8.23.0, fixed in
  8.24.0; the 8.14, 8.16 and 8.20 branches are fixed in 8.14.4, 8.16.3 and
  8.20.3. Sonatype Guide reports it on R curl 8.1.0, 8.2.0 and 8.3.0.
- **Prerequisites:** an SFTP or SCP transfer, with libcurl built on libssh2.
- **Why R's curl cannot reach it:** it can, where the linked libcurl has
  libssh2 and a caller opens an `sftp://` or `scp://` URL. Each row argues
  from its callers: the schemes they admit, on the first request and on a
  redirect.
- **Re-check:** the schemes each caller admits.
- **Review:** 2027-03-01.

## CVE-2026-125700

- **Weakness:** CWE-416, use-after-free: after a handle has sent a mail over
  SMTP or IMAP and its header list is cleared, duplicating the handle uses
  the freed list. Severity Low; curl.se gives no CVSS score. Published
  2026-12-09 (curl.se/docs/CVE-2026-125700.html and .json, read 2026-12-13).
- **Affected:** libcurl, not the curl tool, from 8.3.0 through 8.23.0, fixed
  in 8.24.0; the 8.14, 8.16 and 8.20 branches are fixed in 8.14.4, 8.16.3 and
  8.20.3. Sonatype Guide reports it on R curl 8.3.0 but not on 8.1.0 or 8.2.0:
  a version-number match, as for CVE-2026-87863, so its rows carry
  `reported_from = "8.3.0"`.
- **Prerequisites:** a mail sent over SMTP or IMAP with `CURLOPT_MIMEPOST`,
  then `curl_easy_duphandle()` on that handle.
- **Why R's curl cannot reach it:** the sources of R curl 8.1.0, 8.2.0 and
  8.3.0 call neither `curl_easy_duphandle()` nor the MIME API (checked
  2026-12-13), so no caller of it can duplicate a handle.
- **Re-check:** curl's `src/` for `duphandle` and `curl_mime`.
- **Review:** 2027-03-01.

## CVE-2026-77696

This section is about the R package `openssl`, not curl (seor #20).

- **Weakness:** CWE-208: SM2 signature generation in the OpenSSL C library
  uses variable-time BIGNUM arithmetic on the secret nonce and the private
  key, so signing time leaks information that, over many signatures, can
  recover the key. CVSS 3.7 in Sonatype's record. Advisory:
  openssl-library.org/news/secadv/20260929.txt.
- **Affected:** the OpenSSL C library, fixed in 3.5.9. Sonatype Guide
  reports it on `pkg:cran/openssl` at **3.0.0 only**. Measured 2026-12-21
  with one request of 20 coordinates: 3.0.0 is flagged; 2.4.2, 2.9.9, 3.0.1,
  3.0.17, 3.0.18, 3.0.19, 3.0.20, 3.1.0, 3.2.0, 3.3.0, 3.4.0, 3.4.5, 3.5.0,
  3.5.4, 3.5.8, 3.5.9, 3.6.0, 3.6.2 and 4.0.0 are not. The record carries no
  version range. This is a match on the exact version string "3.0.0", which
  R openssl reached on CRAN, so seor's row carries `reported_from = "3.0.0"`
  and `reported_until = "3.0.0"`.
- **What runs:** the C library the package links. CRAN's macOS binaries of R
  openssl 2.4.2 and 3.0.0 both report "OpenSSL 3.5.4 30 Sep 2025" from
  `openssl_config()$version` (2026-12-21), so there the update changes the
  attribution, not the exposure. On Linux, CI's image included, R openssl
  links the system libssl. The disposition does not rest on either: see the
  next point.
- **Prerequisites:** SM2 signatures produced by the affected library, timed
  by an attacker over many signatures.
- **Why R's openssl cannot reach it:** R openssl 3.0.0 has no SM2 path. Its
  `R/` and `src/` name no SM2 or SM3, `ec_keygen()` offers only P-256, P-384
  and P-521, and its key-type dispatch (`src/keys.c`) errors on any type but
  rsa, dsa, ecdsa, x25519, ed25519, ML-DSA and ML-KEM.
- **seor's route:** robotstxtr 0.3.1 (CRAN) imports httr2, which imports
  openssl. httr2 1.3.0 calls openssl only for `sha256()`, `base64_encode()`,
  `base64_decode()`, `rand_bytes()` and `aes_ctr_*()`, and signs nothing.
  robotstxtr 0.3.1 uses none of httr2's auth helpers. robotstxtr's own
  audit reads its development DESCRIPTION, whose Imports (punycoder, rurl,
  ssrfr) no longer include httr2. So no other fleet repository has openssl in
  its audited closure (2026-12-21), and seor holds the only row.
- **Re-check:** that Sonatype still flags only 3.0.0. Delete the row once no
  audited library (a developer's, CI's snapshot) holds openssl 3.0.0, or
  when robotstxtr's next CRAN release drops httr2, where rule B fails it.
- **Review:** 2027-03-01.
