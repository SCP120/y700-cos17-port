package com.oplus.ocs.camera.producer.info;

import android.app.Application;
import android.hardware.camera2.*;
import android.graphics.*;
import android.content.*;
import android.provider.MediaStore;
import android.net.Uri;
import android.os.HandlerThread;
import android.view.*;
import android.widget.*;
import java.lang.ref.WeakReference;
import java.util.concurrent.atomic.AtomicBoolean;
import java.io.*;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.graphics.ImageFormat;
import android.media.Image;
import android.media.ImageReader;
import android.view.View;
import android.view.ViewTreeObserver;
import android.view.inspector.WindowInspector;
import android.util.Log;
import java.nio.ByteBuffer;
import java.util.WeakHashMap;

public final class TabletPhoto {
    private static final WeakHashMap<View,Boolean> installed = new WeakHashMap<>();

    private static boolean target() {
        return "tb9707f".equals(Build.DEVICE) && "com.oplus.camera".equals(Application.getProcessName());
    }

    public static ImageReader reader(String key,int w,int h,int format,int count,long usage) {
        if (target() && format==ImageFormat.YUV_420_888 && key!=null && key.contains("&surface_key_picture&35&")) {
            Log.i("Y700Roles","Using JPEG capture at "+w+"x"+h);
            return still=ImageReader.newInstance(w,h,ImageFormat.JPEG,count);
        }
        ImageReader r=ImageReader.newInstance(w,h,format,count,usage);
        if(target() && format==35 && key!=null && key.contains("surface_key_preview")){
            live=r;Log.i("Y700Roles","Preview "+w+"x"+h);
        }
        return r;
    }

    public static byte[] jpeg(Image image) {
        if (!target() || image.getFormat()!=ImageFormat.JPEG) return null;
        ByteBuffer bytes=image.getPlanes()[0].getBuffer().duplicate();
        byte[] result=new byte[bytes.remaining()];
        bytes.get(result);
        Log.i("Y700Roles","Received JPEG bytes "+result.length);
        return result;
    }

    private static volatile ImageReader still, live;
    private static volatile CameraCaptureSession current;
    private static final Handler main = new Handler(Looper.getMainLooper());
    private static final HandlerThread worker = new HandlerThread("TabletPhoto");
    private static Handler work;
    private static volatile WeakReference<ImageView> screen=new WeakReference<>(null);
    private static final AtomicBoolean drawing=new AtomicBoolean();
    private static volatile boolean front;
    private static volatile long requested;
    private static void error(Exception e){Log.w("Y700Roles","Camera2 "+e.getClass().getSimpleName()+" "+e.getMessage());}

    private static void alignFocus(CaptureRequest request){
        android.hardware.camera2.params.MeteringRectangle[] regions=request.get(CaptureRequest.CONTROL_AF_REGIONS);
        Rect crop=request.get(CaptureRequest.SCALER_CROP_REGION);
        if(front || regions==null || regions.length==0 || crop==null || crop.isEmpty())return;
        Rect area=regions[0].getRect();
        if(area.isEmpty() || regions[0].getMeteringWeight()==0)return;
        // Rear sensor is rotated 90 degrees in the portrait Camera root.
        float x=1f-(area.exactCenterY()-crop.top)/crop.height();
        float y=(area.exactCenterX()-crop.left)/crop.width();
        main.post(()->{
            ImageView preview=screen.get();
            if(preview==null || !preview.isAttachedToWindow() || front)return;
            View marker=preview.getRootView().findViewById(0x7f0902a9);
            if(marker==null || !(marker.getParent() instanceof View))return;
            View parent=(View)marker.getParent();
            if(parent.getWidth()!=preview.getWidth() || parent.getHeight()!=preview.getHeight())return;
            marker.setX(Math.max(0,Math.min(parent.getWidth()-marker.getWidth(),x*parent.getWidth()-marker.getWidth()/2f)));
            marker.setY(Math.max(0,Math.min(parent.getHeight()-marker.getHeight(),y*parent.getHeight()-marker.getHeight()/2f)));
            Log.i("Y700Roles","AF center "+(marker.getX()+marker.getWidth()/2f)+","+(marker.getY()+marker.getHeight()/2f));
        });
    }

    public static synchronized void bind(CameraCaptureSession session,java.util.List<CaptureRequest> requests){
        if(!target() || live==null || still==null)return;
        try{
            if(work==null){worker.start();work=new Handler(worker.getLooper());}
            front="1".equals(session.getDevice().getId());
            current=session;
            reported=false;
            live.setOnImageAvailableListener(TabletPhoto::frame,work);
            still.setOnImageAvailableListener(TabletPhoto::save,work);
            Log.i("Y700Roles","Bound photo streams "+session.getDevice().getId());
            attach();
            if(requests!=null && !requests.isEmpty())alignFocus(requests.get(0));
        }catch(RuntimeException e){error(e);}
    }

    private static boolean reported;
    private static void frame(ImageReader reader){
        try(Image image=reader.acquireLatestImage()){
            ImageView view=screen.get();
            if(image==null || view==null || drawing.getAndSet(true))return;
            try{
                // Sample the measured 1920x1440 stream at 960x720 before conversion.
                int w=image.getWidth()/2,h=image.getHeight()/2;
                Image.Plane[] planes=image.getPlanes();
                byte[] data=new byte[w*h*3/2];
                for(int i=0;i<3;i++){
                    int rows=i==0?h:h/2, cols=i==0?w:w/2;
                    int stride=planes[i].getRowStride(),step=planes[i].getPixelStride()*2;
                    ByteBuffer buf=planes[i].getBuffer().duplicate();
                    int start=buf.position();
                    byte[] row=new byte[(cols-1)*step+1];
                    for(int y=0;y<rows;y++){
                        buf.position(start+y*stride*2);
                        if(i==0 && step==1)buf.get(data,y*w,w);
                        else {
                            buf.get(row);
                            int offset=y*w+(i==0?0:w*h+(2-i));
                            for(int x=0;x<cols;x++)data[offset+x*(i==0?1:2)]=row[x*step];
                        }
                    }
                }
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                // Use the documented maximum YuvImage quality to avoid preview detail loss.
                new YuvImage(data,ImageFormat.NV21,w,h,null).compressToJpeg(new Rect(0,0,w,h),100,bytes);
                byte[] preview=bytes.toByteArray();
                Bitmap bitmap=BitmapFactory.decodeByteArray(preview,0,preview.length);
                if(!reported){
                    reported=true;
                    Log.i("Y700Roles","Decoded preview "+bitmap.getWidth()+"x"+bitmap.getHeight()+" luma "+(data[w*h/2+w/2]&255));
                }
                main.post(()->{drawing.set(false);if(reader==live && view.isAttachedToWindow()){
                    Matrix transform=new Matrix();
                    transform.postRotate(front?270:90);
                    view.setImageBitmap(Bitmap.createBitmap(bitmap,0,0,bitmap.getWidth(),bitmap.getHeight(),transform,true));view.invalidate();
                }});
            }catch(RuntimeException e){drawing.set(false);error(e);}
        }catch(RuntimeException e){error(e);}
    }

    private static void take(View button){
        try{
            if(!button.isShown() || !button.hasWindowFocus() || button.getContext().getSystemService(android.app.KeyguardManager.class).isKeyguardLocked())return;
            CameraCaptureSession session=current;
            if(session==null)return;
            CaptureRequest.Builder b=session.getDevice().createCaptureRequest(CameraDevice.TEMPLATE_STILL_CAPTURE);
            b.addTarget(still.getSurface());
            int angle=button.getDisplay().getRotation()*90;
            b.set(CaptureRequest.JPEG_ORIENTATION,front?(270+angle)%360:(450-angle)%360);
            requested=android.os.SystemClock.elapsedRealtimeNanos();
            session.capture(b.build(),null,work);
            Log.i("Y700Roles","Still requested");
        }catch(Exception e){requested=0;error(e);}
    }

    private static void save(ImageReader reader){
        try(Image image=reader.acquireNextImage()){
            if(image==null || requested==0 || reader!=still)return;
            requested=0;
            ImageView v=screen.get();
            if(v==null)return;
            byte[] bytes=jpeg(image);
            if(bytes==null)return;
            ContentResolver resolver=v.getContext().getContentResolver();
            ContentValues values=new ContentValues();
            values.put(MediaStore.Images.Media.DISPLAY_NAME,"IMG_"+System.currentTimeMillis()+".jpg");
            values.put(MediaStore.Images.Media.MIME_TYPE,"image/jpeg");
            values.put(MediaStore.Images.Media.RELATIVE_PATH,"DCIM/Camera");
            values.put(MediaStore.Images.Media.IS_PENDING,1);
            Uri uri=resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI,values);
            if(uri==null)throw new IOException("MediaStore insert failed");
            try{
                try(OutputStream out=resolver.openOutputStream(uri)){out.write(bytes);}
                values.clear();values.put(MediaStore.Images.Media.IS_PENDING,0);
                if(resolver.update(uri,values,null,null)!=1)throw new IOException("MediaStore publish failed");
            }catch(Exception e){resolver.delete(uri,null,null);throw e;}
            main.post(()->Toast.makeText(v.getContext(),"✓ DCIM/Camera",Toast.LENGTH_SHORT).show());
            Log.i("Y700Roles","JPEG published");
        }catch(Exception e){error(e);}
    }

    private static void flip(View button){
        Context context=button.getContext();
        while(context instanceof ContextWrapper && !(context instanceof android.app.Activity))context=((ContextWrapper)context).getBaseContext();
        if(!(context instanceof android.app.Activity) || !button.hasWindowFocus() ||
            context.getSystemService(android.app.KeyguardManager.class).isKeyguardLocked())return;
        android.app.Activity activity=(android.app.Activity)context;
        if(!"com.oplus.camera.Camera".equals(activity.getClass().getName()))return;
        String action=activity.getIntent().getAction();
        if(!Intent.ACTION_MAIN.equals(action) && !MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA.equals(action))return;
        Intent next=new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA);
        next.setComponent(activity.getComponentName());
        next.putExtra("android.intent.extra.USE_FRONT_CAMERA",!front);
        next.putExtra("android.intent.extras.CAMERA_FACING",front?0:1);
        next.putExtra("android.intent.extras.LENS_FACING_FRONT",!front);
        Log.i("Y700Roles","Changing photo lens");
        activity.finish();
        activity.startActivity(next);
    }

    private static void setup(View panel){
        if(current==null)return;
        ViewGroup host=panel.getRootView().findViewById(0x7f0905c3);
        if(host==null)return;
        ImageView preview=host.findViewWithTag("TabletPhoto");
        if(preview==null){
            preview=new ImageView(host.getContext());
            preview.setTag("TabletPhoto");
            // The stock preview_talkback FrameLayout shares the focus and face bounds.
            preview.setScaleType(ImageView.ScaleType.FIT_XY);
            preview.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            host.addView(preview,0,new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.MATCH_PARENT));
        }
        preview.setScaleX(front?-1:1);
        screen=new WeakReference<>(preview);
        View button=panel.findViewById(0x7f090682);
        View toggle=panel.findViewById(0x7f090716);
        if(toggle!=null){
            toggle.setEnabled(true);
            toggle.setOnClickListener(TabletPhoto::flip);
            toggle.setOnTouchListener((v,event)->{
                if(event.getActionMasked()==MotionEvent.ACTION_UP && event.getX()>=0 && event.getX()<v.getWidth() && event.getY()>=0 && event.getY()<v.getHeight())flip(v);
                return true;
            });
        }
        if(button!=null){
            button.setOnClickListener(TabletPhoto::take);
            button.setOnTouchListener((v,event)->{
                if(event.getActionMasked()==MotionEvent.ACTION_UP && event.getX()>=0 && event.getX()<v.getWidth() && event.getY()>=0 && event.getY()<v.getHeight())take(v);
                return true;
            });
        }
    }

    public static void attach() {
        if(!target())return;
        new Handler(Looper.getMainLooper()).post(()->{
            for (View root:WindowInspector.getGlobalWindowViews()){
                // IDs from the EX01 Camera 60000 layout dump on this tablet.
                View panel=root.findViewById(0x7f0901a1);
                if(panel!=null)setup(panel);
                if(panel==null || installed.put(panel,Boolean.TRUE)!=null)continue;
                ViewTreeObserver.OnGlobalLayoutListener listener=()->arrange(panel);
                panel.getViewTreeObserver().addOnGlobalLayoutListener(listener);
                arrange(panel);
            }
        });
    }

    private static void place(View v,int x,int y,int w,int h){
        if(v==null || v.getVisibility()==View.GONE || (v.getLeft()==x && v.getTop()==y && v.getWidth()==w && v.getHeight()==h))return;
        v.measure(View.MeasureSpec.makeMeasureSpec(w,View.MeasureSpec.EXACTLY),
                  View.MeasureSpec.makeMeasureSpec(h,View.MeasureSpec.EXACTLY));
        v.layout(x,y,x+w,y+h);
    }

    private static void centerShutter(View button){
        // EX01 MainShutterButton.k5 retains these public drawing rectangles from
        // its first 165 by 4 layout even after it gets a square touch target.
        if(!"com.oplus.camera.control.MainShutterButton".equals(button.getClass().getName()))return;
        try{
            boolean changed=false;
            for(String field:new String[]{"Q2","R2","S2","T2","U2","V2","W2","X2","Y2","Z2"}){
                RectF box=(RectF)button.getClass().getField(field).get(button);
                if(box!=null && !box.isEmpty() && box.centerY()==4/2f){
                    box.offset(0,button.getHeight()/2-box.centerY());
                    changed=true;
                }
            }
            if(changed){
                Log.i("Y700Roles","Updated EX01 shutter drawing bounds");
                button.invalidate();
            }
        }catch(ReflectiveOperationException e){error(e);}
    }

    private static void resizeModeBuffer(View modes){
        // EX01 kr.o0 uses BlendHelper.k to allocate the selected label buffers only
        // once. The first draw used 42 px while the corrected strip needs 100 px.
        if(!"kr.o0".equals(modes.getClass().getName()))return;
        try{
            Object helper=modes.getClass().getField("S2").get(modes);
            if(helper==null || !"com.oplus.camera.util.k0".equals(helper.getClass().getName()))return;
            Class<?> type=helper.getClass();
            Bitmap label=(Bitmap)type.getField("f").get(helper);
            if(label==null || label.getHeight()>=modes.getHeight())return;
            int width=modes.getWidth(),height=modes.getHeight();
            Bitmap next=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);
            Canvas mask=new Canvas(Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888));
            type.getField("c").set(helper,new Canvas(next));
            type.getField("e").set(helper,mask);
            type.getField("f").set(helper,next);
            Log.i("Y700Roles","Label height "+label.getHeight()+" to "+height);
            modes.invalidate();
        }catch(ReflectiveOperationException e){error(e);}
    }

    private static void arrange(View panel){
        if(!(panel.getParent() instanceof View))return;
        View host=(View)panel.getParent();
        View bar=panel.findViewById(0x7f09019f);
        View button=panel.findViewById(0x7f090682);
        View modes=panel.findViewById(0x7f090338);
        if(bar==null || button==null || modes==null)return;
        int w=host.getWidth(), h=host.getHeight(), d=button.getWidth();
        // 1600x2560 is the physical EX01 camera root even after the tablet rotates.
        if(w!=1600 || h!=2560 || d<=0)return;
        // Preserve the measured 100px mode strip, 38px shutter margin and
        // 110px gesture inset observed in the 1280x2560 and native layouts.
        int strip=100, pad=38, inset=110;
        int controls=d+2*pad, total=strip+controls+inset;
        place(panel,0,h-total,w,total);
        place(panel.findViewById(0x7f0901a0),0,0,w,total);
        place(panel.findViewById(0x7f090337),0,0,w,strip);
        place(modes,0,0,w,strip);
        place(bar,0,strip,w,controls);
        place(button,(w-d)/2,pad,d,d);
        centerShutter(button);
        resizeModeBuffer(modes);
        // The original 80 px zoom ring centered 47 px from the mode strip.
        // Move its complete touch container one mode row toward the preview.
        View zoom=host.findViewById(0x7f09088c);
        if(zoom!=null && zoom.getHeight()>0){
            place(zoom,0,h-zoom.getHeight()-strip,w,zoom.getHeight());
        }
        panel.setBackgroundColor(Color.BLACK);
    }
}
