import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import delta.games.lotro.dat.data.*;
import delta.games.lotro.dat.data.geo.*;
import delta.games.lotro.dat.loaders.wstate.QuestEventTargetLocationLoader;

/**
 * Read-only: where every NPC, creature and object stands, from the same client
 * state the quest target positions come from (world layer and content layers).
 * One JSON line per position: did, layer (0 = world), region, block, cell,
 * longitude, latitude. Diagnostics on stderr.
 */
public final class DidGeoExport {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("CLIENT_DIR");
        DatConfiguration cfg = new DatConfiguration();
        cfg.setRootPath(new File(args[0]));
        DataFacade facade = new DataFacade(cfg);
        PrintWriter out = new PrintWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8), true);
        try {
            GeoData data = QuestEventTargetLocationLoader.loadGeoData(facade);
            if (data == null) throw new IllegalStateException("No geo data decoded");
            int count = write(out, data.getWorldGeoData(), 0);
            for (Integer layer : data.getContentLayers()) {
                count += write(out, data.getContentLayerGeoData(layer), layer);
            }
            System.err.println("positions: " + count + ", content layers: " + data.getContentLayers().size());
        } finally {
            facade.dispose();
        }
    }

    static int write(PrintWriter out, ContentLayerGeoData layerData, int layer) {
        if (layerData == null) return 0;
        int count = 0;
        for (Integer did : layerData.getDids()) {
            DidGeoData geo = layerData.getGeoData(did);
            if (geo == null) continue;
            for (DatPosition pos : geo.getPositions()) {
                float[] lonlat = pos.getLonLat();
                out.println("{\"did\":\"" + String.format("%08X", did) + "\",\"layer\":" + layer
                    + ",\"region\":" + pos.getRegion() + ",\"instance\":" + pos.getInstance()
                    + ",\"cell\":\"" + String.format("%08X", pos.getCell()) + "\""
                    + ",\"block_x\":" + pos.getBlockX() + ",\"block_y\":" + pos.getBlockY()
                    + ",\"longitude\":" + lonlat[0] + ",\"latitude\":" + lonlat[1] + "}");
                count++;
            }
        }
        return count;
    }
}
