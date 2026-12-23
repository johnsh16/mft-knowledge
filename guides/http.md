# HTTP: how the RFCs fit together

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> HTTP is a request and response protocol: a client names a resource and an action, and the server answers with a status code and usually some content. The meaning of those messages is defined once, and three versions carry them in different ways.
>
> - **MFT:** Transfer servers use HTTP for browser uploads, administration pages and APIs. The payoff here is knowing which requests are safe to repeat, whose fault a status code is, and why a script can save an error page as if it were data.
> - **IBM i:** The integrated web services server can publish programs and [SQL statements as web services](https://www.ibm.com/support/pages/integrated-web-services-articles), so a partner can ask for data instead of waiting for a file.
> - **Db2:** SQL can make HTTP requests itself, with functions such as [`QSYS2.HTTP_GET` and `HTTP_POST`](https://www.ibm.com/docs/en/ssw_ibm_i_75/sqlp/rbafyhttpoverview.htm). For HTTPS, the server’s certificate must be signed by an authority in the certificate store they use.
> - **DataPower:** This is a reverse proxy, so [that section](#proxies-the-machines-in-between) describes its place in the network. The system behind it sees DataPower’s address, not the client’s. It can also [run SQL against Db2](https://community.ibm.com/community/user/blogs/monica-peddi/2024/10/02/sql-data-source), with [a separate licence](https://community.ibm.com/community/user/blogs/ashwini-b-o/2024/10/04/tenant-configuration-with-sql-data-source-in-datap). IBM’s pages do not name Db2 for i, so confirm that before planning on it.

![Coming in, a partner calls DataPower over HTTPS, and DataPower passes the request to the web services server on IBM i, which runs a program or SQL. Going out, SQL on IBM i calls QSYS2.HTTP_GET to fetch from any web service over HTTPS.](images/http-ibm-path.png)

*Two ways HTTP meets IBM i and Db2*

## What HTTP is, and which RFCs define it

HTTP, the Hypertext Transfer Protocol, started as a way to fetch web pages. It now carries most things that programs say to each other over the internet: web applications, APIs, software updates and file downloads.

The current definition is a set of five RFCs published together in June 2022.

![RFC 9110 (semantics) and RFC 9111 (caching) apply to all versions. RFC 9112, 9113 and 9114 define HTTP/1.1, HTTP/2 and HTTP/3.](images/http-rfcs.png)

*The current HTTP RFCs, all published in June 2022*

The split is the most useful thing to know about them. Earlier RFCs mixed the meaning of messages with the way they were sent. The 2022 set separates the two. A `GET` request or a 404 response means the same thing in every version, so most of this guide applies whichever version is in use.

Older documents are still widely quoted. RFC 2616, from 1999, and RFCs 7230 to 7235, from 2014, have both been replaced. If a manual or audit cites them, the subject is probably still valid, but the current wording is in RFC 9110 to 9112.

RFC 9110 is long, at around 200 pages, and works best as a reference. Sections 9 (methods) and 15 (status codes) answer most questions.

## Requests and responses

Every exchange is one request from the client and one final response from the server. The server never starts the conversation. Each message has a start line, headers and an optional body.

![A PUT request and its 201 response, each with a start line, headers and a body or blank line.](images/http-messages.png)

*An upload and its response, as sent in HTTP/1.1*

The address in the start line identifies a **resource**. This can be a file on a disk, but it does not have to be. It might be a search result, a user account or a running job. What travels in the body is a **representation**: the resource’s current state in some format. The same resource could be sent as a web page to a browser and as JSON to a script.

The web address in a browser holds the same parts. In `https://files.example.com:8443/reports/today?format=csv`:

| Part | Value |
| --- | --- |
| Scheme | `https` |
| Host | `files.example.com` |
| Port | `8443`; left out when it is the default |
| Path | `/reports/today` |
| Query | `format=csv` |

Do not put secrets in the path or query. HTTPS encrypts them on the network, but servers and proxies commonly write whole addresses to their logs, and browsers keep them in history.

In HTTP/1.1 the start line and headers are plain text, so a captured message can be read directly. The `Host` header is required. A server must answer 400 if it is missing.

## Methods

The method says what the client wants done. Two properties matter more than the names, because they decide what is safe to repeat:

- A **safe** method only reads. It should not change anything on the server.
- An **idempotent** method has the same effect whether it is sent once or several times.

| Method | Purpose | Safe | Idempotent |
| --- | --- | --- | --- |
| `GET` | Fetch a resource | Yes | Yes |
| `HEAD` | Fetch only the headers | Yes | Yes |
| `OPTIONS` | Ask what is allowed | Yes | Yes |
| `QUERY` | Search, with the question in the body | Yes | Yes |
| `PUT` | Create or replace the resource at this address | No | Yes |
| `DELETE` | Remove the resource | No | Yes |
| `POST` | Hand data to the server to process | No | No |
| `PATCH` | Change part of a resource | No | No |

Source: [MDN’s method reference](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods). Two more, `CONNECT` and `TRACE`, serve proxies and testing.

### Why idempotent matters

Suppose a client sends a request and the connection drops before the reply. The client cannot know whether the server acted. If the method was `PUT`, it can simply send it again: the file ends up the same. If it was `POST`, a second attempt might create a second order or run a job twice.

This is the main rule for scripts that retry. Retry `GET`, `PUT` and `DELETE` freely. Retry `POST` only if the service says that is safe.

### PUT and POST for uploads

Both can carry a file. With `PUT`, the client chooses the final address, and the body is the file. With `POST`, the server decides what to do with the data. Web page uploads use `POST`, often in a format called `multipart/form-data` that can hold several files and form fields together.

### A recent addition

`QUERY` became [RFC 10008 in June 2026](https://www.infoq.com/news/2026/09/http-query-method/). It allows a long or structured search to go in the body while remaining safe to repeat. Support in servers and tools is still limited.

## Status codes

Every response has a three-digit code. The first digit gives the class, and a client that does not know a code can fall back on the class.

![1xx is in progress and nobody acts yet. 2xx is success and nobody needs to act. 3xx says look elsewhere or use your copy, and the client acts. 4xx is a bad request, for the client to fix. 5xx is a server failure, for the server’s owner.](images/http-status-classes.png)

*The five classes of status code*

The split between 4xx and 5xx tells you whose problem it is. Repeating a 4xx request unchanged rarely helps. A 5xx may clear up by itself.

This is close to FTP’s scheme but not the same. In FTP, 4 means temporary and 5 means permanent. In HTTP, they say which side is at fault. Do not reuse retry rules from one in the other.

| Code | Name | What it usually means |
| --- | --- | --- |
| 200 | OK | The content follows |
| 201 | Created | An upload made a new resource |
| 204 | No Content | It worked, and there is nothing to send back |
| 206 | Partial Content | Part of a file, as requested |
| 301, 308 | Permanent redirect | Use the new address from now on |
| 302, 307 | Temporary redirect | Use the new address this time |
| 304 | Not Modified | Your saved copy is still good |
| 400 | Bad Request | The server could not understand the request |
| 401 | Unauthorized | Not logged in, or the login was refused |
| 403 | Forbidden | Understood, but not allowed |
| 404 | Not Found | No such resource, or the server will not say |
| 405 | Method Not Allowed | The address exists but does not accept this method |
| 412 | Precondition Failed | The resource changed since you last looked |
| 413 | Content Too Large | The upload exceeds a limit |
| 429 | Too Many Requests | Slow down |
| 500 | Internal Server Error | The application failed |
| 502, 504 | Bad Gateway, Gateway Timeout | A proxy could not get an answer from the server behind it |
| 503 | Service Unavailable | Overloaded or down for now |

Three of these are easy to misread:

- **401 and 403.** 401 means “I don’t know who you are”, so logging in may help. 403 means “I won’t do this”, and logging in again as the same user will not help.
- **301 and 302 with `POST`.** For historical reasons, many clients turn a redirected `POST` into a `GET` and drop the body. 307 and 308 were added to forbid that.
- **503 and 429** may include a `Retry-After` header that says how long to wait. A well-behaved script obeys it.

## Headers that matter

Headers are named values that describe the message. Names ignore case. There are hundreds, and a small group explains most behaviour:

| Header | Sent by | What it says |
| --- | --- | --- |
| `Host` | Client | Which site is wanted; one server can hold many |
| `Content-Type` | Both | What the body is, such as `text/csv` |
| `Content-Length` | Both | How many bytes the body has |
| `Accept` | Client | Which formats the client can handle |
| `Authorization` | Client | Proof of identity |
| `Location` | Server | Where to go, for redirects and new resources |
| `Content-Disposition` | Server | Whether to show or save the file, and under what name |
| `Cache-Control` | Both | Whether and how long a copy may be kept |
| `ETag` | Server | A label for this exact version of the resource |

Trust `Content-Type`, not the file extension or the status code. A common trap is a page that says “please log in” or “not found” sent with code 200. The script sees success and saves a web page under the name of a data file.

### Where the body ends

HTTP connections stay open for further requests, so both sides must agree on where each message ends. [RFC 9112](https://datatracker.ietf.org/doc/rfc9112) gives HTTP/1.1 two main ways. `Content-Length` states the size in advance. Chunked encoding sends the body in pieces, each with its own size, and finishes with a piece of size zero. The second suits content whose size is not known at the start.

In both cases a dropped connection is detectable: the body is shorter than promised, or the final empty chunk never arrives. This is an advantage over FTP, which marks the end of a file by closing the connection.

The two methods must not be combined. If a proxy believes one and the server behind it believes the other, an attacker can hide a second request inside the first. This is called request smuggling, and it is why the RFC sets strict rules for messages that carry both.

## Caching and conditional requests

HTTP was designed so that copies can be reused. [RFC 9111](https://rfc-editor.org/info/rfc9111) covers caches, which may sit in the browser, in a proxy or in a delivery network.

`Cache-Control` gives the instructions:

| Value | Meaning |
| --- | --- |
| `max-age=3600` | A copy may be used for an hour without asking |
| `no-cache` | A copy may be kept, but check with the server before each use |
| `no-store` | Do not keep a copy at all |
| `private` | Only the user’s own browser may keep it |

The second name is misleading. `no-cache` allows storing. For confidential files, `no-store` is the one to use.

### Asking “has it changed?”

A server can attach an `ETag`, a label that changes whenever the content does. The client can then make its next request conditional on that label. The same mechanism solves [four different problems](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests):

| Goal | Client sends | If the condition fails |
| --- | --- | --- |
| Avoid downloading the same thing again | `GET` with `If-None-Match` | 304, and the client uses its copy |
| Avoid overwriting someone else’s change | `PUT` with `If-Match` | 412, and nothing is changed |
| Create a file only if it is new | `PUT` with `If-None-Match: *` | 412, and the existing file is safe |
| Resume a broken download | `GET` with `Range` and `If-Range` | 200 with the whole file, because it changed |

The last row is how download managers resume. `Range: bytes=1048576-` asks for everything after the first mebibyte, and the server answers 206 with that part. `If-Range` guards against joining the first half of an old file to the second half of a new one.

Resuming works only if the server supports ranges. It says so with the header `Accept-Ranges: bytes`. Uploads have no finished standard for this. The IETF has [a draft](https://datatracker.ietf.org/doc/draft-ietf-httpbis-resumable-upload/), but for now an interrupted upload usually starts again.

## HTTP/1.1, HTTP/2 and HTTP/3

The three versions carry the same messages. They differ in how well they handle many requests at once.

![HTTP/1.1 sends files one after another. In HTTP/2 a lost packet holds up all files. In HTTP/3 it holds up only the file it belongs to.](images/http-versions.png)

*Three files sent over one connection*

**HTTP/1.1** sends text and handles one exchange at a time on each connection. A large response makes everything behind it wait. Browsers work around this by opening several connections to each site.

**HTTP/2** splits messages into small binary frames, each labelled with a stream number. Many exchanges share one connection, and frames from different streams can be mixed. It also compresses headers. Its weakness is TCP, which delivers bytes strictly in order. One lost packet [holds up every stream](https://rfc-editor.org/rfc/rfc9114) until it is sent again.

**HTTP/3** replaces TCP with QUIC, which runs over UDP. QUIC tracks each stream separately, so a loss affects only the stream it belongs to. Encryption is built in and cannot be turned off.

### How the version is chosen

The client and server agree automatically, and the user sees nothing. For HTTP/2, the choice is made while TLS is being set up. For HTTP/3, the client usually connects with an older version first. The server then advertises HTTP/3 in an `Alt-Svc` header, and the client tries it next time.

If HTTP/3 is blocked, clients fall back to HTTP/2 or 1.1. A firewall that allows TCP port 443 but not UDP port 443 has this effect. Nothing breaks, but the newer version is never used.

### When the version matters

For a single large file on a good network, the three perform much alike. The gains appear with many small requests or a poor connection. For most file transfer work, the version matters less than whether the client can resume and check what it received.

## HTTPS, login and cookies

HTTPS is HTTP inside TLS. The messages are identical. TLS encrypts them and uses a certificate to prove the server’s name. HTTP uses port 80 by default, and HTTPS uses 443.

TLS hides the path, headers, body and passwords. It does not hide the server’s address, and usually not the site’s name, which is sent in the clear while the connection is being set up.

### Redirects and HSTS

Many servers listen on port 80 only to redirect visitors to HTTPS. That first request is still unprotected, and someone on the network could intercept it. HSTS, defined in RFC 6797, closes the gap. The server sends a `Strict-Transport-Security` header, and the browser then refuses to use plain HTTP for that site for a set time.

HSTS is hard to undo. If the certificate later expires, browsers that remember the rule will not let users click past the warning.

### Staying logged in

HTTP is **stateless**: each request stands alone, and the server is not expected to remember the last one. Logins need memory, so something must travel with every request. There are two common ways:

- **An `Authorization` header.** Scripts and APIs use this. `Basic` sends the user name and password on every request in a form that anyone can decode, so it is safe only over HTTPS. `Bearer` sends a token instead.
- **A cookie.** Browsers use this. After login the server sends `Set-Cookie`, and the browser returns the value with each later request.

A session cookie is as good as a password while it lasts. [RFC 6265](https://www.rfc-editor.org/info/rfc6265/) defines attributes that protect it. `Secure` limits it to HTTPS, and `HttpOnly` hides it from scripts in the page. `SameSite`, which browsers support ahead of the updated standard, limits its use by other sites.

## Proxies: the machines in between

HTTP expects other machines on the path. Three kinds are common:

- A **forward proxy** acts for clients, often to control what an office network can reach.
- A **reverse proxy** or load balancer acts for servers. The client believes it is talking to the real server.
- A **delivery network** is a large set of reverse proxies that keep copies near users.

A reverse proxy usually ends the TLS connection itself and opens a second one to the server. This has effects that surprise people:

- **The server sees the proxy’s address, not the client’s.** Proxies pass the original in a header, usually `X-Forwarded-For`. A client can also send that header itself, so trust it only when it comes from your own proxy.
- **Blocking by address can backfire.** If the server blocks an address after several bad logins, and every login comes from the proxy, one careless user can lock out everyone.
- **Limits apply twice.** The proxy has its own maximum upload size and time limit. An upload that fails at a round number of megabytes or seconds may never have reached the server.
- **There are two certificates to renew:** the one the public sees, and the one between the proxy and the server.

When a request fails, first establish which machine answered. The `Server` header or the style of the error page often gives it away. If the server’s own log has no record of the request, the proxy refused it.

## What this means on a Cerberus server

Cerberus uses HTTP for three things, separate from its FTP and SFTP listeners:

| Use | [Default port](https://support.cerberusftp.com/hc/en-us/articles/38912861871891-What-ports-and-URLs-do-I-need-to-open-on-my-Cerberus-FTP-Server) | Who uses it |
| --- | --- | --- |
| Web client | 443 | People moving files in a browser |
| Web administration | 8443 | Administrators |
| SOAP API | Usually the same as web administration | Scripts that manage Cerberus |

- **Plain HTTP.** An HTTP listener can [redirect every request to HTTPS](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm). If port 80 is open at all, that is the only thing it should do.
- **HSTS.** Cerberus offers it on HTTPS listeners, but [only with a certificate from a trusted authority](https://support.cerberusftp.com/hc/en-us/articles/115000022824-How-can-I-enable-Strict-Transport-Security-HSTS). The setting is hidden otherwise, and it needs a service restart.
- **TLS versions.** Cerberus advises [TLS 1.3 and 1.2 only](https://support.cerberusftp.com/hc/en-us/articles/360000499020-How-can-I-make-Cerberus-FTP-Server-secure-).
- **One service.** The web pages are served by the same Windows service as the file transfers. When it restarts, web administration goes away too.

### A real example: the wrong page

A setup script asked a Cerberus server for its SOAP description file, an XML document. The address was slightly wrong, and the server sent back an HTML page. The script then failed with a confusing XML error.

This is the `Content-Type` trap described above. A script that downloads anything should check both the status code and the type before using the content.

SOAP also bends some of HTTP’s rules. It sends almost everything as `POST`, including requests that only read. The method therefore does not tell you whether a call is safe to repeat. You have to know what the operation does.

### Reading a failure

| Symptom | Likely cause | First check |
| --- | --- | --- |
| Certificate warning | Self-signed, expired, or the name does not match | The certificate’s names and dates |
| Connection refused on 8443 | Service stopped or restarting | The Cerberus service in Windows |
| 401 from a script | Missing or wrong credentials | The `Authorization` header |
| 403 after a good login | The user lacks the right | The user’s permissions in Cerberus |
| Redirect loop | A proxy speaks HTTP to a server that insists on HTTPS | How the proxy connects to Cerberus |
| 502 or 504 | The proxy cannot reach Cerberus | Connect to Cerberus directly |
| XML or JSON error in a script | An HTML page came back instead | Status code and `Content-Type` |

Two tools show the whole exchange. In a browser, press F12 and open the Network tab. On a command line, `curl -v https://server/` prints the request and response headers. On Windows PowerShell, type `curl.exe`, because plain `curl` runs a different command.

## Sources

- [RFC 9110, HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html), [RFC 9111, caching](https://rfc-editor.org/info/rfc9111), [RFC 9112, HTTP/1.1](https://datatracker.ietf.org/doc/rfc9112), [RFC 9113, HTTP/2](https://www.rfc-editor.org/info/rfc9113) and [RFC 9114, HTTP/3](https://rfc-editor.org/rfc/rfc9114)
- [RFC 6265, cookies](https://www.rfc-editor.org/info/rfc6265/)
- MDN: [methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods) and [conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)
- [InfoQ on RFC 10008](https://www.infoq.com/news/2026/09/http-query-method/), the `QUERY` method
- Cerberus: [listener settings](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm), [ports](https://support.cerberusftp.com/hc/en-us/articles/38912861871891-What-ports-and-URLs-do-I-need-to-open-on-my-Cerberus-FTP-Server), [HSTS](https://support.cerberusftp.com/hc/en-us/articles/115000022824-How-can-I-enable-Strict-Transport-Security-HSTS) and [security advice](https://support.cerberusftp.com/hc/en-us/articles/360000499020-How-can-I-make-Cerberus-FTP-Server-secure-)
