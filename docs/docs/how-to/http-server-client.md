---
title: HTTP Server and Client
---

Spice ships a blocking HTTP/1.1 server and client in `std/net/http-server` and `std/net/http-client`, built directly
on top of the plain TCP sockets in `std/net/socket`. Both understand request/response framing via `Content-Length`
and chunked transfer encoding, so you get a working HTTP stack without pulling in any third-party dependency.

This tutorial builds a small server with a few routes, and a client that talks to it, as two separate programs -
which is how you would run them in practice.

!!! note "TLS"
    `HttpClient` and `HttpServer` both speak TLS via `std/net/tls`, built on the OpenSSL bindings in
    `std/bindings/openssl` - see [TLS / HTTPS](#tls-https) below. This adds a build-time dependency on OpenSSL
    (`libssl-dev` on Debian/Ubuntu).

## A minimal server

Every server is built around the `HttpServer` struct. Construct it with a port, register routes on it, then `start`
it and let it `run`:

```spice
// server.spice
import "std/net/http";
import "std/net/http-server";

f<int> main() {
    HttpServer server = HttpServer(8080s);

    server.serve("/", "<h1>Hello from Spice!</h1>");

    Result<bool> started = server.start();
    if started.isErr() {
        printf("Failed to start server: %s\n", started.getErr().message);
        return 1;
    }

    printf("Listening on http://127.0.0.1:8080\n");
    Result<bool> ran = server.run();
    if ran.isErr() {
        printf("Server stopped with an error: %s\n", ran.getErr().message);
        return 1;
    }
    return 0;
}
```

`serve` registers a `GET` route that always answers with the same, fixed piece of content - handy for static pages.
`start` binds the port, and `run` then serves connections, forever, until something calls `stop` or a connection can
no longer be accepted. Run it with:

```shell
$ spice run server.spice
Listening on http://127.0.0.1:8080
```

The process keeps running in the foreground; leave it there and press ++ctrl+c++ once you are done with the
tutorial.

## A minimal client

`HttpClient` is the counterpart on the other side. Every call opens its own connection, sends one request, and
closes the connection again once the response has arrived:

```spice
// client.spice
import "std/net/http";
import "std/net/http-client";

f<int> main() {
    HttpClient client = HttpClient();

    Result<HttpResponse> getResult = client.get("http://127.0.0.1:8080/");
    if getResult.isErr() {
        printf("Request failed: %s\n", getResult.getErr().message);
        return 1;
    }

    HttpResponse& response = getResult.unwrap();
    printf("%d %s\n%s\n", response.statusCode, response.reason, response.body);
    return 0;
}
```

With the server from the previous section still running, open a second terminal and run the client:

```shell
$ spice run client.spice
200 OK
<h1>Hello from Spice!</h1>
```

## Adding routes

Besides `serve`, `HttpServer` has one method per HTTP method - `get`, `post`, `put`, `patch` and `delete` - that
takes a path and a handler lambda of type `p(const HttpRequest&, HttpResponse&)`. The handler fills in the response
that is passed to it:

```spice
server.get("/greet", p(const HttpRequest& request, HttpResponse& response) {
    String name = request.getQueryParam("name");
    if name.isEmpty() { name = String("stranger"); }

    String greeting = String("Hello, ");
    greeting.append(name);
    greeting.append('!');
    response.setBody(greeting, CONTENT_TYPE_TEXT);
});
```

`getQueryParam` reads and percent-decodes a value straight out of the query string, so a request to
`/greet?name=Spice` answers with `Hello, Spice!`, while a plain `/greet` falls back to `Hello, stranger!`.

!!! note "Routing is exact-match"
    A route only answers the exact path it was registered for - `/a` and `/a/` are different routes, path
    parameters such as `/users/{id}` are not supported, and the query string never takes part in the match. Read
    dynamic parts of the path yourself out of `request.getPath()`, and query parameters via `getQueryParam`.

A path that exists for another method answers `405 Method Not Allowed` automatically, and a `HEAD` request is
answered from the matching `GET` route with the body dropped - you don't need to register those cases yourself.

## Request and response bodies

A handler reads the request body straight off the `request.body` field, and hands a response body to
`response.setBody` together with its media type. `setJsonBody` and `setHtmlBody` are shorthands for the two most
common cases:

```spice
server.post("/users", p(const HttpRequest& request, HttpResponse& response) {
    response.setStatus(STATUS_CREATED);
    String body = String("{\"received\":");
    body.append(request.body);
    body.append('}');
    response.setJsonBody(body);
});
```

`std/net/http` defines constants for the common status codes (`STATUS_OK`, `STATUS_CREATED`, `STATUS_NOT_FOUND`,
`STATUS_INTERNAL_SERVER_ERROR`, ...) and media types (`CONTENT_TYPE_TEXT`, `CONTENT_TYPE_HTML`, `CONTENT_TYPE_JSON`,
...), so you rarely have to spell out a raw number or MIME string yourself.

## Handling unmatched requests

Without any configuration, a request that matches no route gets a plain `404`. Register a custom handler with
`setNotFoundHandler` to answer it differently:

```spice
server.setNotFoundHandler(p(const HttpRequest& request, HttpResponse& response) {
    const String path = request.getPath();
    String message = String("No route for ");
    message.append(path);
    response.setBody(message, CONTENT_TYPE_TEXT);
});
```

The status code is already set to `404` by the time your handler runs - you only need to fill in the body.

## Sending more than GET

`HttpClient` mirrors the server's set of methods - `get`, `head`, `post`, `put`, `patch` and `delete` - plus a
`request` method that takes an arbitrary `HttpMethod` for anything that does not fit the named ones. `post`, `put`
and `patch` take a body and a content type, just like `setBody` does on the server side:

```spice
String payload = String("{\"name\":\"Spice\"}");
Result<HttpResponse> created = client.post("http://127.0.0.1:8080/users", payload, CONTENT_TYPE_JSON);
if created.isErr() {
    printf("Request failed: %s\n", created.getErr().message);
    return 1;
}
HttpResponse& createdResponse = created.unwrap();
printf("%d %s\n", createdResponse.statusCode, createdResponse.body);
```

A handful of public fields on `HttpClient` let you adjust its behavior:

```spice
client.setDefaultHeader("Authorization", "Bearer secret-token"); // sent with every request
client.timeoutMillis = 5000l;  // per read/write timeout, 0 to block indefinitely
client.maxRedirects = 0u;      // hand 3xx responses back as-is instead of following them
```

`defaultHeaders` fields are only added to a request if it does not already carry a field with that name, so a
one-off request can always override them.

Redirects are followed up to `maxRedirects` times. A redirect from `https` to plain `http` is not followed, the client
returns the redirect response instead. The credentials of a request, its `Authorization` and `Cookie` fields, whether set
on the request or as default fields, are only sent to the host and port of the requested URL: once a redirect leads to
another host or port, the rest of the redirect chain goes without them, also if it leads back.

## Concurrent connections and limits

`run` serves up to `workerCount` connections at the same time, on worker threads, so a client, that sends its request
slowly, does not hold up the others. Further connections wait until a worker is free. The handlers are still called one
at a time, so they need no synchronization among each other - a handler, that takes long, delays the other responses,
though. `handleNextRequest` serves a single connection on the calling thread instead.

A handful of public fields on `HttpServer` limit what a single client can take from the server:

```spice
server.workerCount = 16s;                // connections served at the same time
server.connectionTimeoutMillis = 60000l; // from accepting a connection until its response is sent, 0 for no limit
server.timeoutMillis = 30000l;           // per read/write timeout, 0 to block indefinitely
server.maxHeadSize = 65536l;             // size of the request head
server.maxMessageSize = 8388608l;        // size of the request body
```

The values above are the defaults. `start` launches a watchdog thread, that shuts down every connection, that is not done
after `connectionTimeoutMillis`, e.g. because its client sends the request one byte at a time, so set it before `start`.
A request, whose head or body is too large, is answered with `400 Bad Request`. The worker threads and the watchdog refer
to the server, so it must stay in place, i.e. not be moved or copied, from `start` until `close`. Called while `run`
serves on another thread, `close` acts like `stop`, and `run` closes the server, once it has served the connections, that
it accepted until then.

## Header fields and message framing

Header fields often carry untrusted input, e.g. a redirect target taken from a query parameter. When a request or a
response is written to the wire, such input cannot break the message apart:

- CR, LF and NUL in field values, in the reason phrase and in the HTTP version are replaced with spaces, so a value can
  never end its line early and inject further header fields or a whole message.
- A field, whose name is not a valid token (RFC 9110, section 5.6.2), is left out.
- Spaces and control characters in the request target are percent-encoded.

On the receiving side, the head of a message is parsed just as strictly, since recipients, that split it into fields
differently, could disagree about its framing:

- Lines end with CRLF. A bare CR or LF and a NUL anywhere in the head make the message malformed.
- A field name has to be a token, so whitespace in front of the colon is an error, like a field line without a colon.
- A field line, that starts with whitespace (obs-fold), is an error in a request. In a response, it continues the previous
  field and is joined to it with a space.
- The start line has to carry a well-formed HTTP version, e.g. `HTTP/1.1`.

`parseRequest`, `parseResponse`, `receiveRequest` and `receiveResponse` return an error for such a message, and
`HttpServer` answers such a request with `400 Bad Request`.

A message, whose `Content-Length` fields are malformed or announce different lengths, is rejected as well,
since it is ambiguous where its body ends - which is how request smuggling works. `receiveRequest` and `receiveResponse`
return an error then, and `HttpServer` answers such a request with `400 Bad Request`. Announcing the same length more
than once, e.g. as `Content-Length: 5, 5`, is fine.

A body is chunked, if `chunked` is the final transfer coding of all `Transfer-Encoding` fields together, as a list
element of its own (`HttpHeaders.isChunked`, `HttpHeaders.getTransferCodings`). The chunked framing is checked just as
strictly:

- `chunked` more than once or not as the final coding is an error.
- A request with both `Transfer-Encoding` and `Content-Length`, or with `Transfer-Encoding` but without `chunked`, is
  rejected. A response without `chunked` as final coding runs until the connection closes.
- A chunk size, that does not fit into a `long`, chunk data, that is not followed by CRLF, and a body, that ends without
  the empty line after the last chunk (and its trailer fields), are errors.
- A chunk size line, that does not end within the maximum message size, is cut off.

## TLS / HTTPS

`HttpClient.get` (and the other request methods) transparently use TLS whenever the URL starts with `https://` - no
extra code needed on the client side beyond the URL itself:

```spice
Result<HttpResponse> secure = client.get("https://example.com/");
```

By default, the server's certificate is verified against the operating system's trust store, and its host name is
checked against the URL. On Windows, that is the certificate store of Windows: the certificates it trusts for server
authentication. The `SSL_CERT_FILE` and `SSL_CERT_DIR` environment variables replace the trust store of the operating
system with the given PEM file or directory. Point verification at a specific CA bundle instead - for example to talk to a server with
a self-signed certificate - with `trustedCaFile`:

```spice
client.trustedCaFile = String("./ca-bundle.pem");
```

There is no way to switch verification off: a client that does not verify the server it talks to gets no real
confidentiality guarantee, so `std/net/tls` does not offer that option.

To serve https instead of plain http, call `useTls` with a certificate and private key (PEM files) before `start`:

```spice
HttpServer server = HttpServer(8443s);
Result<bool> tlsConfigured = server.useTls("./cert.pem", "./key.pem");
if tlsConfigured.isErr() {
    printf("Could not configure TLS: %s\n", tlsConfigured.getErr().message);
    return 1;
}
```

Everything else - routes, handlers, `start`/`run`/`stop` - stays the same; only the listening socket's connections
are now TLS-handshaked before their request is read.

## Host name resolution

The client accepts host names, IPv4 addresses and IPv6 addresses, the latter in brackets like in any URL
(`http://[::1]:8080/`). `openClientSocket` in `std/net/socket` resolves host names with the resolver of `std/net/dns`,
which is written in Spice: it looks the name up in the hosts file and asks the name servers for its IPv4 (A) and IPv6
(AAAA) addresses, over UDP with a fallback to TCP for large answers. Addresses from the hosts file win over the ones
from DNS, and the names of the search list are asked for in their order. For each name, the IPv4 addresses are tried
first, one after the other; the IPv6 addresses are only looked up, if none of them accepts the connection. The first
name, that has any address, is the last one to be tried.

Host names have to be fully spelled out: shorthand forms of IPv4 addresses, that the C library accepts, like `127.1`
or `0x7f000001`, are rejected as malformed host names, also on Windows.

On Linux and macOS, the resolver reads `/etc/hosts` and the name servers from `/etc/resolv.conf`. Windows has no
`resolv.conf`, so there the name servers and DNS suffixes of the network adapters, that are up, take its place, and the
hosts file is read from `%SystemRoot%\System32\drivers\etc\hosts`.

The resolver does not go through the name resolution of the C library or the operating system. On Linux, this keeps
statically linked programs working on systems with an older glibc than the one they were linked against. On the other
hand, name sources other than the hosts file and DNS, like mDNS for `.local` names, are not available, and resolution
policies of the operating system are not applied: on macOS, name servers that only apply to certain domains (e.g. the
ones of a VPN, see `scutil --dns`) are not consulted, and on Windows, the Name Resolution Policy Table and DNS over HTTPS
are not taken into account.

You can also use the resolver directly, e.g. to look up the addresses of a host without connecting to it:

```spice
import "std/data/vector";
import "std/net/dns";
import "std/net/ip-address";

f<int> main() {
    Result<Vector<IpAddress>> addresses = resolveHostAddresses(String("example.com"));
    if addresses.isErr() {
        printf("Lookup failed: %s\n", addresses.getErr().getMessage());
        return 1;
    }
    foreach const IpAddress& address : addresses.unwrap() {
        printf("%s\n", address.toString().getRaw());
    }
}
```

To connect with a resolver of your own, e.g. one with a fixed set of name servers, pass it to `openClientSocket`.
Replace `192.0.2.53`, an address reserved for documentation, with the address of your name server:

```spice
DnsConfig config = parseResolvConf(String("nameserver 192.0.2.53\noptions timeout:2\n"));
DnsResolver resolver = DnsResolver(config, getSystemHostsFilePath());
Result<Socket> socket = openClientSocket("example.com", 443s, resolver);
```

## Putting it all together

**`server.spice`:**

```spice
import "std/net/http";
import "std/net/http-server";

f<int> main() {
    HttpServer server = HttpServer(8080s);

    server.serve("/", "<h1>Hello from Spice!</h1>");

    server.get("/greet", p(const HttpRequest& request, HttpResponse& response) {
        String name = request.getQueryParam("name");
        if name.isEmpty() { name = String("stranger"); }

        String greeting = String("Hello, ");
        greeting.append(name);
        greeting.append('!');
        response.setBody(greeting, CONTENT_TYPE_TEXT);
    });

    server.post("/users", p(const HttpRequest& request, HttpResponse& response) {
        response.setStatus(STATUS_CREATED);
        String body = String("{\"received\":");
        body.append(request.body);
        body.append('}');
        response.setJsonBody(body);
    });

    server.setNotFoundHandler(p(const HttpRequest& request, HttpResponse& response) {
        const String path = request.getPath();
        String message = String("No route for ");
        message.append(path);
        response.setBody(message, CONTENT_TYPE_TEXT);
    });

    Result<bool> started = server.start();
    if started.isErr() {
        printf("Failed to start server: %s\n", started.getErr().message);
        return 1;
    }

    printf("Listening on http://127.0.0.1:8080\n");
    Result<bool> ran = server.run();
    if ran.isErr() {
        printf("Server stopped with an error: %s\n", ran.getErr().message);
        return 1;
    }
    return 0;
}
```

**`client.spice`:**

```spice
import "std/net/http";
import "std/net/http-client";

f<int> main() {
    HttpClient client = HttpClient();

    Result<HttpResponse> index = client.get("http://127.0.0.1:8080/");
    HttpResponse& indexResponse = index.unwrap();
    printf("index: %d %s\n", indexResponse.statusCode, indexResponse.body);

    Result<HttpResponse> greet = client.get("http://127.0.0.1:8080/greet?name=Spice");
    HttpResponse& greetResponse = greet.unwrap();
    printf("greet: %d %s\n", greetResponse.statusCode, greetResponse.body);

    String payload = String("{\"name\":\"Spice\"}");
    Result<HttpResponse> created = client.post("http://127.0.0.1:8080/users", payload, CONTENT_TYPE_JSON);
    HttpResponse& createdResponse = created.unwrap();
    printf("users: %d %s\n", createdResponse.statusCode, createdResponse.body);

    Result<HttpResponse> missing = client.get("http://127.0.0.1:8080/missing");
    HttpResponse& missingResponse = missing.unwrap();
    printf("missing: %d %s\n", missingResponse.statusCode, missingResponse.body);

    return 0;
}
```

Run the server in one terminal and the client in another:

```shell
$ spice run server.spice
Listening on http://127.0.0.1:8080
```

```shell
$ spice run client.spice
index: 200 <h1>Hello from Spice!</h1>
greet: 200 Hello, Spice!
users: 201 {"received":{"name":"Spice"}}
missing: 404 No route for /missing
```

!!! tip "Skipping error handling in a demo"
    The full example above calls `unwrap()` straight away for brevity. `unwrap()` aborts the program if the
    `Result` holds an error, so in real code check `isErr()` first, the way the earlier sections do.
