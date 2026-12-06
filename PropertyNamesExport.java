import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;
import delta.games.lotro.dat.data.DataFacade;
import delta.games.lotro.dat.data.DatConfiguration;
import delta.games.lotro.dat.data.PropertyDefinition;

/** Read-only: resolve property definition names (decimal ids to names), JSONL out. */
public final class PropertyNamesExport {
  static String json(String s) {
    StringBuilder b = new StringBuilder("\"");
    for (char c : s.toCharArray()) {
      if (c == '"' || c == '\\') b.append('\\').append(c);
      else if (c < 32) b.append(String.format("\\u%04x", (int) c));
      else b.append(c);
    }
    return b.append('"').toString();
  }

  public static void main(String[] args) throws Exception {
    if (args.length != 3) throw new IllegalArgumentException("CLIENT_DIR IDS_FILE OUT_FILE");
    DatConfiguration cfg = new DatConfiguration();
    cfg.setRootPath(new File(args[0]));
    cfg.setLocale("en");
    DataFacade data = new DataFacade(cfg);
    try {
      List<String> lines = Files.readAllLines(Paths.get(args[1]), StandardCharsets.UTF_8);
      StringBuilder out = new StringBuilder();
      for (String line : lines) {
        if (line.trim().isEmpty()) continue;
        int id = Integer.parseInt(line.trim());
        PropertyDefinition def = data.getPropertiesRegistry().getPropertyDef(id);
        out.append("{\"id\":").append(id).append(",\"name\":")
           .append(def == null ? "null" : json(def.getName())).append("}\n");
      }
      Files.write(Paths.get(args[2]), out.toString().getBytes(StandardCharsets.UTF_8));
      System.out.println("written " + args[2]);
    } finally {
      data.dispose();
    }
  }
}
