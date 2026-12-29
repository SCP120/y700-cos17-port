import com.android.tools.smali.baksmali.Adaptors.ClassDefinition;
import com.android.tools.smali.baksmali.BaksmaliOptions;
import com.android.tools.smali.baksmali.formatter.BaksmaliWriter;
import com.android.tools.smali.dexlib2.*;
import com.android.tools.smali.dexlib2.iface.*;
import java.io.StringWriter;
import java.util.HashMap;
import java.nio.file.*;

class Verify {
    static String dump(ClassDef c) throws Exception {
        var opts = new BaksmaliOptions();
        opts.sequentialLabels = true;
        var def = new ClassDefinition(opts,c);
        var target = new StringWriter();
        def.writeTo(new BaksmaliWriter(target));
        if (def.hadValidationErrors()) throw new IllegalStateException(c.toString());
        // DEX implicit boolean defaults are false. Jumbo uses a wider index for the same string.
        return target.toString().replaceAll("(?m)^([.]field .* static final blacklist [A-Za-z_]+:Z) = false$","$1").replace("    const-string/jumbo ", "    const-string ");
    }
    public static void main(String[] args) throws Exception {
        var original = new HashMap<String,ClassDef>();
        for(var c:DexFileFactory.loadDexFile("classes.dex",Opcodes.forApi(29)).getClasses())
            original.put(c.getType(),c);
        int changed = 0;
        System.out.println(original.size()+" classes");
        for(var c:DexFileFactory.loadDexFile("packed.dex",Opcodes.forApi(29)).getClasses()){
            var a = dump(original.remove(c.getType()));
            var b = dump(c);
            if (a.equals(b)) continue;
            if (++changed<=10 || c.getType().equals(FeedWindow.ROOT)){
                System.out.println(c.getType());
                String stem = c.getType().equals(FeedWindow.ROOT)?"window":"diff"+changed;
                Files.writeString(Path.of(stem+".old"),a);
                Files.writeString(Path.of(stem+".new"),b);
            }
        }
        System.out.println(changed+" changed, "+original.size()+" missing");
        if (changed!=1 || !original.isEmpty()) throw new IllegalStateException();
    }
}
