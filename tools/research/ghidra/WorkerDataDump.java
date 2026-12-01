// Dumps global data symbols (names in DATA_SYMBOLS, comma separated) from the program image: for a structure every component as
// "<symbol>.<field> @<offset> <type> len=<n> : <values>", values as signed numbers of the element size (1/2/4 bytes).
// Read only. Made for the worker formulas (Daniel 01.12.2026 19:18 "Ja, Daten lesen"): animation tables, unit speeds, priorities.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.Data;
import ghidra.program.model.symbol.Symbol;
import java.io.*;

public class WorkerDataDump extends GhidraScript {
    private PrintWriter out;

    private String values(Address a, int len, int elem) throws Exception {
        StringBuilder sb = new StringBuilder();
        boolean allZero = true;
        for (int i = 0; i + elem <= len; i += elem) {
            long v;
            Address p = a.add(i);
            if (elem == 1) v = getByte(p);
            else if (elem == 2) v = getShort(p);
            else v = getInt(p);
            if (v != 0) allZero = false;
            if (sb.length() > 0) sb.append(' ');
            sb.append(v);
        }
        return (allZero ? "ALLZERO " : "") + sb;
    }

    private int elemSize(DataType t) {
        if (t instanceof Array) {
            DataType e = ((Array) t).getDataType();
            int n = e.getLength();
            return (n == 1 || n == 2 || n == 4) ? n : 4;
        }
        int n = t.getLength();
        return (n == 1 || n == 2) ? n : 4;
    }

    private void dumpComponents(String prefix, Address base, Structure s) throws Exception {
        for (DataTypeComponent c : s.getDefinedComponents()) {
            String name = c.getFieldName() == null ? ("field_0x" + Integer.toHexString(c.getOffset())) : c.getFieldName();
            DataType t = c.getDataType();
            Address a = base.add(c.getOffset());
            if (t instanceof Structure) {
                dumpComponents(prefix + "." + name, a, (Structure) t);
                continue;
            }
            out.println(prefix + "." + name + " @0x" + Integer.toHexString(c.getOffset()) + " " + t.getName() + " len=" + c.getLength()
                    + " : " + values(a, c.getLength(), elemSize(t)));
        }
    }

    public void run() throws Exception {
        out = new PrintWriter(new OutputStreamWriter(new FileOutputStream(System.getenv("DATA_OUT")), "UTF-8"));
        for (String name : System.getenv("DATA_SYMBOLS").split(",")) {
            name = name.trim();
            if (name.isEmpty()) continue;
            boolean found = false;
            for (Symbol sym : currentProgram.getSymbolTable().getSymbols(name)) {
                found = true;
                Address a = sym.getAddress();
                Data d = getDataAt(a);
                DataType t = d == null ? null : d.getDataType();
                out.println("##### " + name + " @" + a + " type=" + (t == null ? "none" : t.getName()) + " len=" + (t == null ? 0 : t.getLength())
                        + " block=" + currentProgram.getMemory().getBlock(a).getName()
                        + " initialized=" + currentProgram.getMemory().getBlock(a).isInitialized());
                if (t instanceof Structure) dumpComponents(name, a, (Structure) t);
                else if (t != null) out.println(name + " : " + values(a, Math.min(t.getLength(), 4096), elemSize(t)));
                else out.println(name + " raw int32 x128 : " + values(a, 512, 4));  // untyped symbol: raw words for reading by hand
            }
            if (!found) out.println("##### " + name + " NOT FOUND");
        }
        out.close();
    }
}
