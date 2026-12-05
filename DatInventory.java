import java.io.*;
import java.util.*;
import delta.games.lotro.dat.archive.*;
import delta.games.lotro.dat.data.*;
import delta.games.lotro.dat.utils.BufferUtils;

/** Inventory real archive entries, never brute-force a guessed ID range. */
public final class DatInventory {
    static SortedSet<Long> ids = new TreeSet<>();
    static void walk(DATArchive archive, DirectoryEntry directory) throws Exception {
        archive.ensureLoaded(directory);
        for (FileEntry entry : directory.getFiles()) ids.add(entry.getFileId());
        for (DirectoryEntry child : directory.getDirectories()) walk(archive, child);
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("CLIENT_DIR");
        DATArchive archive = new DATArchive(new File(args[0], "client_gamelogic.dat"));
        try {
            archive.open();
            walk(archive, archive.getRootEntry());
            Map<String,Integer> types = new TreeMap<>();
            int matched = 0;
            for (long id : ids) {
                String prefix = String.format("%02X",id >>> 24);
                types.put(prefix,types.getOrDefault(prefix,0)+1);
                if (id >= 0x70000000L && id <= 0x77FFFFFFL) {
                    byte[] data = archive.loadEntry(id);
                    if (data != null && data.length >= 8) {
                        int cls = BufferUtils.getDoubleWordAt(data,4);
                        System.out.println(String.format("%08X\t%d",id,cls));
                        matched++;
                    }
                }
            }
            System.err.println("Archive entries="+ids.size()+" WState candidates="+matched+" prefixes="+types);
        } finally { archive.close(); }
    }
}
