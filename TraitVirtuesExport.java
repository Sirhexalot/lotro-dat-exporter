import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;
import java.util.Map;
import delta.games.lotro.dat.data.DataFacade;
import delta.games.lotro.dat.data.DatConfiguration;
import delta.games.lotro.dat.loaders.wstate.WStateDataSet;
import delta.games.lotro.dat.wlib.ClassInstance;

/**
 * Read-only: the virtue rank property map (trait id -> property id) of the
 * trait control record, the same map LOTRO Companion's MainTraitDataLoader uses.
 * JSON out: {"traitId": propertyId, ...}
 */
public final class TraitVirtuesExport {
  @SuppressWarnings("unchecked")
  public static void main(String[] args) throws Exception {
    if (args.length != 2) throw new IllegalArgumentException("CLIENT_DIR OUT_FILE");
    DatConfiguration cfg = new DatConfiguration();
    cfg.setRootPath(new File(args[0]));
    cfg.setLocale("en");
    DataFacade data = new DataFacade(cfg);
    try {
      WStateDataSet wstate = data.loadWState(0x7000025B);
      List<Integer> refs = wstate.getOrphanReferences();
      if (refs.size() != 1) throw new IllegalStateException("unexpected references: " + refs.size());
      ClassInstance control = (ClassInstance) wstate.getValueForReference(refs.get(0).intValue());
      Map<Integer,Integer> properties = (Map<Integer,Integer>) control.getAttributeValue("m_aahVirtues");
      if (properties == null) properties = (Map<Integer,Integer>) control.getAttributeValue(0);
      if (properties == null) throw new IllegalStateException("no virtue map");
      StringBuilder out = new StringBuilder("{\n");
      int i = 0;
      for (Map.Entry<Integer,Integer> entry : properties.entrySet()) {
        out.append("  \"").append(entry.getValue()).append("\": ").append(entry.getKey());
        if (++i < properties.size()) out.append(',');
        out.append('\n');
      }
      out.append("}\n");
      Files.write(Paths.get(args[1]), out.toString().getBytes(StandardCharsets.UTF_8));
      System.out.println("written " + args[1] + " (" + properties.size() + " entries)");
    } finally {
      data.dispose();
    }
  }
}
