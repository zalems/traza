package ar.com.alvatic.traza.tecnicos;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/** La foto que se está sacando: un solo archivo, en la carpeta temporal de la app. */
public class FotoTomada extends ContentProvider {
    static final Uri DIRECCION = Uri.parse("content://ar.com.alvatic.traza.tecnicos.foto/foto.jpg");

    static File archivo(Context c) {
        return new File(c.getCacheDir(), "foto.jpg");
    }

    private void comprobar(Uri u) throws FileNotFoundException {
        if (!DIRECCION.equals(u)) throw new FileNotFoundException();
    }

    @Override
    public ParcelFileDescriptor openFile(Uri u, String modo) throws FileNotFoundException {
        comprobar(u);
        return ParcelFileDescriptor.open(archivo(getContext()), ParcelFileDescriptor.parseMode(modo));
    }

    @Override
    public Cursor query(Uri u, String[] columnas, String filtro, String[] valores, String orden) {
        String[] pedidas = columnas != null ? columnas : new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(pedidas, 1);
        Object[] fila = new Object[pedidas.length];
        for (int i = 0; i < pedidas.length; i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(pedidas[i])) fila[i] = "foto.jpg";
            else if (OpenableColumns.SIZE.equals(pedidas[i])) fila[i] = archivo(getContext()).length();
        }
        c.addRow(fila);
        return c;
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public String getType(Uri u) {
        return "image/jpeg";
    }

    @Override
    public Uri insert(Uri u, ContentValues v) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int delete(Uri u, String filtro, String[] valores) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int update(Uri u, ContentValues v, String filtro, String[] valores) {
        throw new UnsupportedOperationException();
    }
}
