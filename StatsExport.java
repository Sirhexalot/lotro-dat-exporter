import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import delta.games.lotro.dat.DATConstants;
import delta.games.lotro.dat.data.*;
import delta.games.lotro.dat.data.strings.*;

/** Read-only dump of the client's property metadata (the stats table).
 *  Output: JSONL, one record per metadata entry, all requested languages. */
public final class StatsExport {
  static String json(String s) {
    if (s == null) return "null";
    StringBuilder b = new StringBuilder("\"");
    for (char c : s.toCharArray()) {
      if (c == '"' || c == '\\') b.append('\\').append(c);
      else if (c < 32) b.append(String.format("\\u%04x", (int) c));
      else b.append(c);
    }
    return b.append('"').toString();
  }

  static final int STATS_INDEX = 1879048724;

  public static void main(String[] args) throws Exception {
    if (args.length != 3) throw new IllegalArgumentException("CLIENT_DIR LOCALES OUT_FILE");
    DatConfiguration cfg = new DatConfiguration();
    cfg.setRootPath(new File(args[0]));
    cfg.setLocale("en");
    DataFacade facade = new DataFacade(cfg);
    try {
      String[] locales = args[1].split(",");
      Map<String,StringsManager> managers = new TreeMap<>();
      for (String locale : locales) managers.put(locale, facade.getGlobalStringsManager().getStringsManager(locale));
      PropertiesSet index = facade.loadProperties(STATS_INDEX + DATConstants.DBPROPERTIES_OFFSET);
      Object[] ids = (Object[]) index.getProperty("PropertyMetaData_PropertyMetaDataList");
      PropertiesRegistry registry = facade.getPropertiesRegistry();
      StringBuilder out = new StringBuilder();
      int written = 0;
      for (Object idObj : ids) {
        int metadataId = ((Integer) idObj).intValue();
        PropertiesSet props = facade.loadProperties(metadataId + DATConstants.DBPROPERTIES_OFFSET);
        if (props == null) continue;
        Integer propertyId = (Integer) props.getProperty("PropertyMetaData_Property");
        if (propertyId == null) continue;
        PropertyDefinition definition = registry.getPropertyDef(propertyId.intValue());
        if (definition == null) continue;
        StringInfo nameInfo = (StringInfo) props.getPropertyValueByName("PropertyMetaData_Name").getComplement();
        StringBuilder names = new StringBuilder("{");
        boolean first = true;
        for (Map.Entry<String,StringsManager> entry : managers.entrySet()) {
          String text = nameInfo == null ? null : StringInfoUtils.renderStringInfo(entry.getValue(), nameInfo);
          if (!first) names.append(",");
          first = false;
          names.append(json(entry.getKey())).append(":").append(json(text));
        }
        names.append("}");
        Integer percentage = (Integer) props.getProperty("PropertyMetaData_DisplayAsPercentage");
        boolean isPercentage = percentage != null && percentage.intValue() == 1;
        int propertyIdValue = propertyId.intValue();
        if (propertyIdValue == 268460448) isPercentage = false;
        out.append("{\"metadata_id\":").append(metadataId)
           .append(",\"id\":").append(propertyIdValue)
           .append(",\"key\":").append(json(definition.getName()))
           .append(",\"type\":").append(json(String.valueOf(definition.getPropertyType())))
           .append(",\"percentage\":").append(isPercentage)
           .append(",\"names\":").append(names)
           .append("}\n");
        written++;
      }
      Files.write(Paths.get(args[2]), out.toString().getBytes(StandardCharsets.UTF_8));
      System.out.println("written " + written);
    } finally {
      facade.dispose();
    }
  }
}
