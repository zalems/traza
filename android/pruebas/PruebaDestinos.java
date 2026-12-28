import ar.com.alvatic.traza.tecnicos.Destinos;

/** Qué se abre dentro de la app y qué afuera. La corre armar.sh antes de armar el APK. */
public class PruebaDestinos {
    static int fallas = 0;

    static void es(String url, Destinos.Donde esperado) {
        Destinos.Donde d = Destinos.de(url);
        if (d != esperado) {
            fallas++;
            System.out.println("!! " + url + ": " + d + ", se esperaba " + esperado);
        }
    }

    public static void main(String[] a) {
        es("https://traza.alvatic.com.ar/app/#reclamos", Destinos.Donde.ADENTRO);
        es("https://traza.alvatic.com.ar/login.html?volver=/app/", Destinos.Donde.ADENTRO);
        es("https://TRAZA.alvatic.com.ar/", Destinos.Donde.ADENTRO);
        es("https://traza.alvatic.com.ar:443/", Destinos.Donde.ADENTRO);
        es("http://traza.alvatic.com.ar/app/", Destinos.Donde.NADA);
        es("https://traza.alvatic.com.ar@otro.ejemplo/", Destinos.Donde.NADA);
        es("https://traza.alvatic.com.ar:8443/", Destinos.Donde.AFUERA);
        es("https://traza.alvatic.com.ar.otro.ejemplo/", Destinos.Donde.AFUERA);
        es("https://wa.me/5493476123456", Destinos.Donde.AFUERA);
        es("https://www.google.com/maps/dir/?api=1&destination=-32.85,-61.15", Destinos.Donde.AFUERA);
        es("tel:+5493476123456", Destinos.Donde.AFUERA);
        es("javascript:alert(1)", Destinos.Donde.NADA);
        es("intent://x#Intent;scheme=foo;end", Destinos.Donde.NADA);
        es("file:///data/x", Destinos.Donde.NADA);
        es("cualquier cosa", Destinos.Donde.NADA);
        es(null, Destinos.Donde.NADA);
        if (fallas > 0) System.exit(1);
        System.out.println("destinos: todo bien");
    }
}
