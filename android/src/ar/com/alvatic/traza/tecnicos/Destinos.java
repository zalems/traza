package ar.com.alvatic.traza.tecnicos;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

/** Adónde va cada dirección que se toca. Sin clases de Android, para poder probarlo solo. */
public final class Destinos {
    public static final String SITIO = "traza.alvatic.com.ar";
    public static final String INICIO = "https://" + SITIO + "/app/";

    public enum Donde { ADENTRO, AFUERA, NADA }

    private Destinos() {}

    public static Donde de(String url) {
        if (url == null) return Donde.NADA;
        URI u;
        try {
            u = new URI(url);
        } catch (URISyntaxException e) {
            return Donde.NADA;
        }
        String esquema = u.getScheme() == null ? "" : u.getScheme().toLowerCase(Locale.ROOT);
        if (esquema.equals("tel")) return Donde.AFUERA;
        if (!esquema.equals("https") || u.getHost() == null || u.getUserInfo() != null) return Donde.NADA;
        boolean propio = u.getHost().equalsIgnoreCase(SITIO) && (u.getPort() == -1 || u.getPort() == 443);
        return propio ? Donde.ADENTRO : Donde.AFUERA;
    }
}
