import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import delta.games.lotro.dat.data.*;
import delta.games.lotro.dat.data.enums.*;
import delta.games.lotro.dat.data.strings.*;

/** Read-only: dumps the category enums (names in every installed language) to JSON.
 *  Same boundary as the other export tools: DAT in, JSON out, nothing written to the client.
 */
public final class EnumExport {
  static String json(String s) {
    StringBuilder b = new StringBuilder("\"");
    for (char c : s.toCharArray()) {
      if (c == '"' || c == '\\') b.append('\\').append(c);
      else if (c < 32) b.append(String.format("\\u%04x", (int) c));
      else b.append(c);
    }
    return b.append('"').toString();
  }
  static final int[][] ENUMS = { {587202585, 0}, {587202588, 1}, { 587202775 },
                                 { 587203433 }, { 587203489 }, { 587203310 }, { 587203438 },
                                 { 587202663 }, { 587202600 }, { 587202810 },
                                 { 587202614 }, { 587202636 }, { 587202574 },
                                 { 587202586 } };
  static final String[] NAMES = { "QuestCategory", "AccomplishmentUITab", "MapNoteType",
                                  "TraitTreeType", "TraitTreeBranchType", "TraitGroup",
                                  "TraitTreeCell", "ItemQuality", "DamageType", "ItemSturdiness",
                                  "ItemClass", "EquipmentCategory", "CharacterClass",
                                  "SkillCategory" };

  public static void main(String[] args) throws Exception {
    if (args.length != 3) throw new IllegalArgumentException("CLIENT_DIR LOCALES OUT_FILE");
    DatConfiguration cfg = new DatConfiguration();
    cfg.setRootPath(new File(args[0]));
    cfg.setLocale("en");
    DataFacade data = new DataFacade(cfg);
    try {
      String[] locales = args[1].split(",");
      Map<String,StringsManager> managers = new TreeMap<>();
      for (String locale : locales) managers.put(locale, data.getGlobalStringsManager().getStringsManager(locale));
      StringBuilder out = new StringBuilder("{\n");
      for (int e = 0; e < ENUMS.length; e++) {
        EnumMapper mapper = data.getEnumsManager().getEnumMapper(ENUMS[e][0]);
        if (mapper == null) throw new IllegalStateException("Enum not found: " + ENUMS[e][0]);
        out.append("  ").append(json(NAMES[e])).append(": {\n");
        List<Integer> keys = new ArrayList<>(mapper.getKeys());
        Collections.sort(keys);
        for (int i = 0; i < keys.size(); i++) {
          Integer key = keys.get(i);
          StringInfo info = mapper.getStringInfo(key);
          out.append("    ").append(json(String.valueOf(key))).append(": {");
          boolean first = true;
          String literal = (info == null) ? mapper.getString(key) : null;
          for (Map.Entry<String,StringsManager> entry : managers.entrySet()) {
            String text = (info == null) ? literal : StringInfoUtils.renderStringInfo(entry.getValue(), info);
            if (!first) out.append(", ");
            first = false;
            out.append(json(entry.getKey())).append(": ").append(text == null ? "null" : json(text));
          }
          out.append("}").append(i + 1 < keys.size() ? "," : "").append("\n");
        }
        out.append("  }").append(e + 1 < ENUMS.length ? "," : "").append("\n");
      }
      out.append("}\n");
      Files.write(Paths.get(args[2]), out.toString().getBytes(StandardCharsets.UTF_8));
      System.out.println("written " + args[2]);
    } finally { data.dispose(); }
  }
}
