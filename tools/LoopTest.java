import com.sun.net.httpserver.*;
import java.net.*;
import java.net.http.*;

public class LoopTest {
    public static void main(String[] args) throws Exception {
        String bindHost = args.length > 0 ? args[0] : "127.0.0.1";
        String connectHost = args.length > 1 ? args[1] : "127.0.0.1";
        HttpServer s = HttpServer.create(new InetSocketAddress(bindHost, 0), 0);
        s.createContext("/", ex -> {
            byte[] b = "OK".getBytes();
            ex.sendResponseHeaders(200, b.length);
            ex.getResponseBody().write(b);
            ex.close();
        });
        s.start();
        int port = s.getAddress().getPort();
        System.out.println("bound " + bindHost + ":" + port);
        HttpClient c = HttpClient.newHttpClient();
        HttpResponse<String> r = c.send(
            HttpRequest.newBuilder(new URI("http://" + connectHost + ":" + port + "/")).build(),
            HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP " + r.statusCode() + " body=" + r.body());
        s.stop(0);
        System.out.println("LOOPBACK_OK");
    }
}
