// Lists every function whose full name contains one of the parts in LIST_PARTS (comma separated, case-insensitive) into LIST_OUT.
// Read only. Made for the worker state table (Daniel 01.12.2026 18:34: "baue das für alle mit allen status").
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import java.io.*;

public class WorkerStateListFunctions extends GhidraScript {
    public void run() throws Exception {
        PrintWriter out = new PrintWriter(new OutputStreamWriter(new FileOutputStream(System.getenv("LIST_OUT")), "UTF-8"));
        String[] parts = System.getenv("LIST_PARTS").split(",");
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            String name = f.getName(true);
            for (String p : parts) {
                if (!p.isEmpty() && name.toLowerCase().contains(p.trim().toLowerCase())) {
                    out.println(f.getEntryPoint() + " " + name);
                    break;
                }
            }
        }
        out.close();
    }
}
