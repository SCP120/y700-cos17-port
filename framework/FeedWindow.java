import com.android.tools.smali.dexlib2.*;
import com.android.tools.smali.dexlib2.builder.*;
import com.android.tools.smali.dexlib2.builder.instruction.*;
import com.android.tools.smali.dexlib2.iface.*;
import com.android.tools.smali.dexlib2.immutable.*;
import com.android.tools.smali.dexlib2.immutable.reference.*;
import com.android.tools.smali.dexlib2.rewriter.*;
import com.android.tools.smali.dexlib2.writer.pool.DexPool;
import java.util.List;
import static com.android.tools.smali.dexlib2.Opcode.*;

class FeedWindow {
    static final String ATTR = "Landroid/view/WindowManager$LayoutParams;";
    static final String STRING = "Ljava/lang/String;";
    static final String ROOT = "Landroid/view/ViewRootImplExtImpl;";
    static BuilderInstruction call(String method, String output, String... inputs) {
        return new BuilderInstruction35c(INVOKE_VIRTUAL, 1 + inputs.length, 3, 0, 0, 0, 0,
            new ImmutableMethodReference(ATTR, method, List.of(inputs), output));
    }
    static Method patch(Method m) {
        if (!m.getDefiningClass().equals(ROOT) || !m.getName().equals("updateAttributes")) return m;
        var body = new MutableMethodImplementation(m.getImplementation());
        if (body.getRegisterCount()!=4 || !m.getParameterTypes().equals(List.of(ATTR)) || !body.getTryBlocks().isEmpty())
            throw new IllegalArgumentException(m.toString());
        var resume = body.newLabelForIndex(0);
        // EX01 dumpsys shows TYPE_BASE_APPLICATION, COLOR_MODE_HDR and 2x requested by Facebook.
        List<BuilderInstruction> checks = List.of(
            new BuilderInstruction21t(IF_EQZ,3,resume),
            new BuilderInstruction22c(IGET,0,3,new ImmutableFieldReference(ATTR,"type","I")),
            new BuilderInstruction11n(CONST_4,1,1),
            new BuilderInstruction22t(IF_NE,0,1,resume),
            call("getColorMode","I"),
            new BuilderInstruction11x(MOVE_RESULT,0),
            new BuilderInstruction11n(CONST_4,1,2),
            new BuilderInstruction22t(IF_NE,0,1,resume),
            call("getDesiredHdrHeadroom","F"),
            new BuilderInstruction11x(MOVE_RESULT,0),
            new BuilderInstruction31i(CONST,1,Float.floatToIntBits(2f)),
            new BuilderInstruction23x(CMPL_FLOAT,0,0,1),
            new BuilderInstruction21t(IF_NEZ,0,resume),
            new BuilderInstruction35c(INVOKE_STATIC,0,0,0,0,0,0,
                new ImmutableMethodReference("Landroid/app/ActivityThread;","currentPackageName",List.of(),STRING)),
            new BuilderInstruction11x(MOVE_RESULT_OBJECT,1),
            new BuilderInstruction31c(CONST_STRING_JUMBO,0,new ImmutableStringReference("com.facebook.katana")),
            new BuilderInstruction35c(INVOKE_VIRTUAL,2,0,1,0,0,0,
                new ImmutableMethodReference(STRING,"equals",List.of("Ljava/lang/Object;"),"Z")),
            new BuilderInstruction11x(MOVE_RESULT,0),
            new BuilderInstruction21t(IF_EQZ,0,resume),
            new BuilderInstruction31i(CONST,0,Float.floatToIntBits(1f)),
            call("setDesiredHdrHeadroom","V","F"),
            new BuilderInstruction11n(CONST_4,0,0),
            call("setColorMode","V","I")
        );
        for(int i=0;i<checks.size();i++) body.addInstruction(i,checks.get(i));
        return new ImmutableMethod(m.getDefiningClass(),m.getName(),m.getParameters(),m.getReturnType(),
            m.getAccessFlags(),m.getAnnotations(),m.getHiddenApiRestrictions(),body);
    }
    public static void main(String[] args) throws Exception {
        var base = DexFileFactory.loadDexFile("classes.dex", Opcodes.forApi(29));
        var rw = new DexRewriter(new RewriterModule(){
            @Override public Rewriter<Method> getMethodRewriter(Rewriters r){return FeedWindow::patch;}
        });
        DexPool.writeTo("new.dex",rw.getDexFileRewriter().rewrite(base));
    }
}
