import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.lang.reflect.Array;
import java.util.*;
import delta.games.lotro.dat.DATConstants;
import delta.games.lotro.dat.data.*;
import delta.games.lotro.dat.data.strings.*;
import delta.games.lotro.dat.archive.DATLocalFilesManager;
import delta.games.lotro.dat.utils.BufferUtils;
import delta.games.lotro.dat.data.geo.*;
import delta.games.lotro.dat.loaders.wstate.QuestEventTargetLocationLoader;
import delta.games.lotro.dat.loaders.*;

/** Minimal read-only DAT backend. JSONL on stdout, diagnostics on stderr. */
public final class DatSourceReader {
    static String json(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 32) b.append(String.format("\\u%04x", (int)c));
            else b.append(c);
        }
        return b.append('"').toString();
    }
    static String value(Object v) {
        if (v == null) return "null";
        if (v instanceof PropertiesSet) return properties((PropertiesSet)v);
        if (v.getClass().isArray()) {
            List<String> a = new ArrayList<>();
            for (int i=0; i<Array.getLength(v); i++) a.add(value(Array.get(v,i)));
            return "[" + String.join(",",a) + "]";
        }
        if (v instanceof Boolean || v instanceof Byte || v instanceof Short || v instanceof Integer || v instanceof Long) return v.toString();
        if (v instanceof Float || v instanceof Double) return Double.isFinite(((Number)v).doubleValue()) ? v.toString() : "null";
        if (v instanceof String) return json((String)v);
        // Never pretend an opaque library object is decoded structured data.
        return "{\"opaque_type\":" + json(v.getClass().getName()) + ",\"display\":" + json(v.toString()) + "}";
    }
    static String property(PropertyValue p) {
        if (p instanceof ArrayPropertyValue) {
            List<String> a = new ArrayList<>();
            for (PropertyValue item : ((ArrayPropertyValue)p).getValues()) a.add(property(item));
            return "[" + String.join(",",a) + "]";
        }
        Object info = p.getComplement();
        if (info instanceof StringInfo) {
            Map<String,String> texts = new TreeMap<>();
            for (String locale : locales) {
                String s = StringInfoUtils.renderStringInfo(managers.get(locale), (StringInfo)info);
                // Rendering drops variable text such as German gender pairs
                // ("Geselle"/"Gesellin"). The format keeps them as ${...} markers,
                // which the importers resolve.
                // Choices such as ${NAME:Geselle[m]|Gesellin[f]} are dropped even inside longer text, so
                // whenever the format carries one, the format is kept instead.
                String format = StringInfoUtils.buildStringFormat(managers.get(locale), (StringInfo)info);
                boolean hasVariables = format != null && format.contains("${");
                if (s == null || s.trim().isEmpty() || hasVariables) {
                    if (format != null && !format.trim().isEmpty()) s = format;
                }
                texts.put(locale, s == null ? "null" : json(s));
            }
            List<String> fields = new ArrayList<>();
            for (Map.Entry<String,String> e : texts.entrySet()) fields.add(json(e.getKey())+":"+e.getValue());
            String key = null;
            if (info instanceof TableEntryStringInfo) {
                TableEntryStringInfo tableInfo = (TableEntryStringInfo) info;
                key = "key:" + tableInfo.getTableId() + ":" + tableInfo.getTokenId();
            }
            String keyField = (key == null) ? "" : ",\"key\":" + json(key);
            return "{\"value\":" + value(p.getValue()) + ",\"texts\":{" + String.join(",",fields) + "}" + keyField + "}";
        }
        return value(p.getValue());
    }
    static String properties(PropertiesSet p) {
        List<String> names = new ArrayList<>(p.getPropertyNames());
        Collections.sort(names);
        List<String> fields = new ArrayList<>();
        for (String name : names) fields.add(json(name)+":"+property(p.getPropertyValueByName(name)));
        return "{" + String.join(",", fields) + "}";
    }
    static List<String> locales;
    static Map<String,StringsManager> managers = new HashMap<>();
    static String locations(DataFacade facade) {
        GeoData data = QuestEventTargetLocationLoader.loadGeoData(facade);
        if (data == null) throw new IllegalStateException("No target location data decoded");
        List<String> points = new ArrayList<>();
        for (AchievableGeoData achievement : data.getAllAchievableGeoData()) {
            for (int objective : achievement.getObjectiveIndexes()) {
                for (int condition : achievement.getConditionIndexes(objective)) {
                    for (AchievableGeoDataItem item : achievement.getConditionData(objective,condition)) {
                        DatPosition pos = item.getPosition();
                        String position = "null";
                        if (pos != null) {
                            float[] lonlat = pos.getLonLat();
                            position = "{\"region\":"+pos.getRegion()+",\"instance\":"+pos.getInstance()
                                +",\"cell\":"+json(String.format("%08X",pos.getCell()))
                                +",\"block_x\":"+pos.getBlockX()+",\"block_y\":"+pos.getBlockY()
                                +",\"local_x\":"+value(pos.getPosition().getX())
                                +",\"local_y\":"+value(pos.getPosition().getY())
                                +",\"local_z\":"+value(pos.getPosition().getZ())
                                +",\"longitude\":"+value(lonlat[0])+",\"latitude\":"+value(lonlat[1])
                                +",\"conversion\":\"dat-utils getLonLat; map attribution not verified\"}";
                        }
                        points.add("{\"id\":"+json(String.format("%08X",achievement.getAchievableId()))
                            +",\"objective_index\":"+objective+",\"condition_index\":"+condition
                            +",\"target_id\":"+json(String.format("%08X",item.getDid()))
                            +",\"key\":"+(item.getKey()==null?"null":json(item.getKey()))
                            +",\"key2\":"+(item.getKey2()==null?"null":json(item.getKey2()))
                            +",\"position\":"+position+"}");
                    }
                }
            }
        }
        return "{\"QuestEventTargetLocations\":["+String.join(",",points)+"]}";
    }
    /** The client's named places table (0x0E000004), read like PlacesLoader. */
    static String places(DataFacade facade, long did) throws Exception {
        byte[] data = facade.loadData(did);
        if (data == null) return null;
        java.io.ByteArrayInputStream bis = new java.io.ByteArrayInputStream(data);
        long storedDid = BufferUtils.readUInt32(bis);
        if (storedDid != did) throw new IllegalStateException("Unexpected DID " + storedDid);
        int count = BufferUtils.readTSize(bis);
        List<String> rows = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            String name = BufferUtils.readPrefixedUtf16String(bis);
            DatPosition pos = GeoLoader.readPosition(bis);
            int area = BufferUtils.readUInt32(bis);
            int echo = BufferUtils.readUInt32(bis);
            if (echo != area) throw new IllegalStateException("Mismatch area " + echo + " != " + area);
            float[] lonlat = PositionDecoder.decodePosition(pos.getBlockX(), pos.getBlockY(),
                    pos.getPosition().getX(), pos.getPosition().getY());
            rows.add("{\"name\":" + json(name) + ",\"region\":" + pos.getRegion()
                    + ",\"longitude\":" + value(lonlat[0]) + ",\"latitude\":" + value(lonlat[1])
                    + ",\"area\":" + area + ",\"block_x\":" + pos.getBlockX()
                    + ",\"block_y\":" + pos.getBlockY() + "}");
        }
        return "{\"id\":" + json(String.format("%08X", did)) + ",\"places\":["
                + String.join(",", rows) + "]}";
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("CLIENT_DIR LOCALES_COMMA_SEPARATED IDS_FILE");
        File root = new File(args[0]);
        locales = Arrays.asList(args[1].split(","));
        DATLocalFilesManager files = new DATLocalFilesManager(root);
        for (String locale : locales) if (!files.hasLocale(locale)) throw new IllegalArgumentException("Client locale not installed: " + locale);
        DatConfiguration cfg = new DatConfiguration();
        cfg.setRootPath(root);
        cfg.setLocale(locales.get(0));
        DataFacade facade = new DataFacade(cfg);
        PrintWriter out = new PrintWriter(new OutputStreamWriter(System.out,StandardCharsets.UTF_8),true);
        try {
            for (String locale : locales) managers.put(locale,facade.getGlobalStringsManager().getStringsManager(locale));
            for (String line : Files.readAllLines(Paths.get(args[2]),StandardCharsets.UTF_8)) {
                if (line.trim().isEmpty()) continue;
                long id = Long.parseLong(line.trim().replaceFirst("^0[xX]",""),16);
                String hex = String.format("%08X",id);
                try {
                    byte[] state = facade.loadData(id);
                    int cls = state != null && state.length >= 8 ? BufferUtils.getDoubleWordAt(state,4) : -1;
                    if (id == 0x0E000004L) {
                        out.println(places(facade, id));
                        continue;
                    }
                    if (cls == 2461) {
                        out.println("{\"id\":"+json(hex)+",\"class_index\":"+cls+",\"properties\":"+locations(facade)+"}");
                        continue;
                    }
                    PropertiesSet props = facade.loadProperties(id + DATConstants.DBPROPERTIES_OFFSET);
                    if (props == null || props.getPropertiesCount()==0) throw new IOException("No properties decoded");
                    out.println("{\"id\":"+json(hex)+",\"class_index\":"+cls+",\"properties\":"+properties(props)+"}");
                } catch (Exception e) {
                    out.println("{\"id\":"+json(hex)+",\"error\":"+json(e.toString())+"}");
                }
            }
        } finally { facade.dispose(); }
    }
}
