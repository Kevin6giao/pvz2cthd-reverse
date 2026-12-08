package com.popcap.SexyAppFramework;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;

/**
 * Loopback HTTP server that lives inside the game process.
 *
 * The native HTTP client must perform a genuine socket exchange; short-circuiting it in
 * Java makes the native layer conclude the network is unavailable and stop creating
 * transactions (fact/x-pvz2-java-interpose-blocks-transactions.md). AndroidHttpTransaction
 * rewrites every "http://" to "http://127.0.0.1:8099/", so the original host arrives as
 * the first path segment and this server can tell endpoints apart.
 *
 * Response bodies come from the app private dir (built by tools/sd_build.py):
 *     fake_resp_v202.bin    cloud.pvz2android.*
 *     fake_resp_shop.bin    pvz-shop*
 *     fake_resp_empty.bin   everything else ({'r':0} as StructuredData)
 * A missing file yields an empty 200, so the client never sees a transport error.
 *
 * Compiled with javac + d8 and shipped as an extra classesN.dex: handwriting this class
 * in smali made it fail ART verification, which took the whole referencing method down.
 */
public class FakeSrv implements Runnable {

    private static final int PORT = 8099;
    private static final String DIR = "/data/data/com.popcap.pvz2cthd/files/";

    private static volatile FakeSrv sInstance;

    private static void log(String s) {
        java.io.FileOutputStream f = null;
        try {
            f = new java.io.FileOutputStream(DIR + "fakesrv.log", true);
            f.write((s + "\n").getBytes("UTF-8"));
        } catch (Throwable ignored) {
        } finally {
            if (f != null) { try { f.close(); } catch (Throwable ignored) { } }
        }
    }

    public static synchronized void startServer() {
        log("startServer entered");
        if (sInstance != null) {
            log("already running");
            return;
        }
        sInstance = new FakeSrv();
        // same shape as AndroidHttpTransaction.Start(): new Thread(runnable).start()
        Thread t = new Thread(sInstance, "FakeSrv");
        t.setDaemon(true);
        t.start();
        log("thread started");
    }

    @Override
    public void run() {
        log("run entered");
        ServerSocket server;
        try {
            server = new ServerSocket(PORT, 0x32, InetAddress.getByName("127.0.0.1"));
        } catch (Throwable t) {
            log("bind failed: " + t);
            return;
        }
        log("bound 8099");
        while (true) {
            Socket s = null;
            try {
                s = server.accept();
                handle(s);
            } catch (Throwable t) {
                // keep serving
            } finally {
                if (s != null) {
                    try { s.close(); } catch (Throwable ignored) { }
                }
            }
        }
    }

    private static void handle(Socket s) throws IOException {
        InputStream in = s.getInputStream();
        byte[] buf = new byte[8192];
        int n = in.read(buf);
        String req = n > 0 ? new String(buf, 0, n, "UTF-8") : "";

        String name = "fake_resp_empty.bin";
        if (req.contains("cloud.pvz2android")) {
            name = "fake_resp_v202.bin";
        } else if (req.contains("pvz-shop")) {
            name = "fake_resp_shop.bin";
        }

        byte[] body = readFile(DIR + name);
        OutputStream out = s.getOutputStream();
        String header = "HTTP/1.1 200 OK\r\n"
                + "Content-Type: application/octet-stream\r\n"
                + "Content-Length: " + body.length + "\r\n"
                + "Connection: close\r\n\r\n";
        out.write(header.getBytes("UTF-8"));
        out.write(body);
        out.flush();
    }

    private static byte[] readFile(String path) {
        RandomAccessFile f = null;
        try {
            f = new RandomAccessFile(path, "r");
            int len = (int) f.length();
            byte[] b = new byte[len];
            f.readFully(b);
            return b;
        } catch (Throwable t) {
            return new byte[0];
        } finally {
            if (f != null) {
                try { f.close(); } catch (Throwable ignored) { }
            }
        }
    }
}
