using System;
using System.IO;
using System.IO.Compression;
using System.Globalization;
using System.Diagnostics;
using System.Drawing;
using System.Reflection;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using Dict=System.Collections.Generic.Dictionary<string,object>;
[assembly: AssemblyTitle("PulseLab")]
[assembly: AssemblyProduct("PulseLab")]
[assembly: AssemblyDescription("PulseLab 便携版 · 音乐可视化工作台")]
[assembly: AssemblyVersion("0.0.9.0")]
[assembly: AssemblyFileVersion("0.0.9.0")]

static class Entry {
 internal static readonly string Home=Path.GetDirectoryName(Path.GetFullPath(typeof(Entry).Assembly.Location));
 internal static readonly string Bin=Path.Combine(Home,"Runtime","Editor"),
   PythonDir=Path.Combine(Home,"Runtime","Python"),WebView=Path.Combine(Home,"Runtime","WebView2"),
   Models=Path.Combine(Home,"Models"),Config=Path.Combine(Home,"Config"),Logs=Path.Combine(Home,"Logs"),
   Cache=Path.Combine(Home,"Cache"),Temp=Path.Combine(Cache,"Temp"),Jobs=Path.Combine(Cache,"Jobs"),
   BrowserCache=Path.Combine(Cache,"WebView"),Profile=Path.Combine(Home,"Projects","Profile"),
   Backups=Path.Combine(Home,"Projects","Backups"),Exports=Path.Combine(Home,"Exports");
 internal static readonly Dictionary<string,string> Folders=new Dictionary<string,string>{
  {"root",Home},{"models",Models},{"runtime",Path.Combine(Home,"Runtime")},{"projects",Path.Combine(Home,"Projects")},
  {"backups",Backups},{"exports",Exports},{"cache",Cache},{"logs",Logs},{"config",Config}
 };
 static readonly StringComparison CI=StringComparison.OrdinalIgnoreCase;
 internal static bool Inside(string name){
  if(String.IsNullOrWhiteSpace(name)||!Path.IsPathRooted(name))return false;
  var full=Path.GetFullPath(name);
  string prefix=Home.TrimEnd(Path.DirectorySeparatorChar)+Path.DirectorySeparatorChar;
  if(!full.StartsWith(prefix,CI)&&!String.Equals(full,Home,CI))return false;
  if(full.Substring(Path.GetPathRoot(full).Length).IndexOf(':')>=0)return false;
  for(string p=full;p!=null;p=Path.GetDirectoryName(p)){
   try{if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)return false;}
   catch(FileNotFoundException){}catch(DirectoryNotFoundException){}
  }
  return true;
 }
 internal static void CheckFolder(string dir){
  if(!Inside(dir))throw new IOException("目录超出便携范围或含目录链接，请使用本机普通文件夹。"+dir);
  Directory.CreateDirectory(dir);
 }
 internal static string Encoder(){
  string dir=Path.Combine(PythonDir,"Lib","site-packages","imageio_ffmpeg","binaries");
  if(!Inside(dir)||!Directory.Exists(dir))return null;
  foreach(var path in Directory.GetFiles(dir,"ffmpeg*.exe"))if(Inside(path))return path;
  return null;
 }
 internal static void Prepare(){
  if(Home.StartsWith(@"\\")||!Inside(Home))throw new IOException("请将 PulseLab 完整解压到本机可写磁盘。");
  Directory.SetCurrentDirectory(Home);
  foreach(var file in new[]{Path.Combine(Bin,"app","index.html"),Path.Combine(Bin,"WebView2Loader.dll"),
        Path.Combine(PythonDir,"python.exe"),Path.Combine(WebView,"msedgewebview2.exe")}){
   if(!Inside(file)||!File.Exists(file))throw new FileNotFoundException("便携组件不完整，请重新解压。"+file);
  }
  foreach(string dir in new[]{Home,Models,Config,Logs,Jobs,Temp,BrowserCache,Profile,Backups,Exports,PythonDir,
      Path.Combine(PythonDir,"Lib","site-packages"),Path.Combine(Cache,"Home"),Path.Combine(Cache,"Local"),Path.Combine(Config,"Roaming")}){
    CheckFolder(dir);
    using(var probe=new FileStream(Path.Combine(dir,".probe-"+Guid.NewGuid().ToString("N")),FileMode.CreateNew,FileAccess.Write,FileShare.None,512,FileOptions.DeleteOnClose))probe.WriteByte(0);
  }
  // Only affect this process and its children.
  foreach(var key in new[]{"TEMP","TMP","TMPDIR"})Environment.SetEnvironmentVariable(key,Temp);
  Environment.SetEnvironmentVariable("WEBVIEW2_BROWSER_EXECUTABLE_FOLDER",WebView);
  Environment.SetEnvironmentVariable("WEBVIEW2_USER_DATA_FOLDER",Profile);
  foreach(var key in new[]{"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS","WEBVIEW2_RELEASE_CHANNEL_PREFERENCE","WEBVIEW2_PIPE_FOR_SCRIPT_DEBUGGER","WEBVIEW2_WAIT_FOR_SCRIPT_DEBUGGER","CHROME_LOG_FILE","CHROME_USER_DATA_DIR","SSLKEYLOGFILE"})
    Environment.SetEnvironmentVariable(key,null);
  Environment.SetEnvironmentVariable("CUDA_CACHE_PATH",Path.Combine(Cache,"CUDA"));
 }
 internal static void ChildEnvironment(ProcessStartInfo pi){
  var env=pi.EnvironmentVariables;
  var names=new List<string>();
  foreach(string k in env.Keys)if(k.StartsWith("PIP_",CI)||k.StartsWith("PYTHON",CI)||k.StartsWith("HF_",CI)||k.StartsWith("MODELSCOPE_",CI))names.Add(k);
  foreach(string k in names)env.Remove(k);
  foreach(string k in new[]{"VIRTUAL_ENV","CONDA_PREFIX","TRANSFORMERS_CACHE","IMAGEIO_FFMPEG_EXE","FFREPORT","PYTORCH_PRETRAINED_BERT_CACHE","PYTORCH_TRANSFORMERS_CACHE","NUMBA_DEBUG_CACHE","UV_CACHE_DIR","TORCH_LOGS_OUT"})env.Remove(k);
  string user=Path.Combine(Cache,"Home");
  env["USERPROFILE"]=env["HOME"]=user;
  env["HOMEDRIVE"]=Path.GetPathRoot(user).TrimEnd(Path.DirectorySeparatorChar);
  env["HOMEPATH"]=user.Substring(env["HOMEDRIVE"].Length);
  env["APPDATA"]=Path.Combine(Config,"Roaming");env["LOCALAPPDATA"]=Path.Combine(Cache,"Local");
  env["TEMP"]=env["TMP"]=env["TMPDIR"]=env["GRADIO_TEMP_DIR"]=Temp;
  env["PATH"]=String.Join(Path.PathSeparator.ToString(),new[]{PythonDir,Path.Combine(PythonDir,"DLLs"),Path.Combine(PythonDir,"Scripts"),Environment.SystemDirectory,Environment.GetFolderPath(Environment.SpecialFolder.Windows)});
  env["XDG_CACHE_HOME"]=Cache;env["XDG_DATA_HOME"]=user;env["XDG_CONFIG_HOME"]=Config;
  env["PIP_CONFIG_FILE"]="nul";env["PIP_CACHE_DIR"]=Path.Combine(Cache,"pip");env["PIP_NO_CACHE_DIR"]="1";
  env["PIP_DISABLE_PIP_VERSION_CHECK"]="1";env["PYTHONUTF8"]="1";env["PYTHONNOUSERSITE"]="1";env["PYTHONDONTWRITEBYTECODE"]="1";
  env["PYTHONUSERBASE"]=Path.Combine(Cache,"PyUser");env["PYTHONPYCACHEPREFIX"]=Path.Combine(Cache,"Pycache");
  env["HF_HOME"]=Path.Combine(Cache,"HF");env["HF_TOKEN_PATH"]=Path.Combine(Config,"hf-token");
  env["HUGGINGFACE_HUB_CACHE"]=env["HF_HUB_CACHE"]=Path.Combine(Cache,"HF","hub");
  env["HUGGINGFACE_ASSETS_CACHE"]=env["HF_ASSETS_CACHE"]=Path.Combine(Cache,"HF","assets");
  env["HF_MODULES_CACHE"]=Path.Combine(Cache,"HF","modules");env["HF_DATASETS_CACHE"]=Path.Combine(Cache,"HF","datasets");
  env["HF_XET_CACHE"]=Path.Combine(Cache,"HF","xet");env["HF_HUB_DISABLE_TELEMETRY"]="1";
  env["MODELSCOPE_HOME"]=Path.Combine(Cache,"ModelScope");env["MODELSCOPE_CACHE"]=Path.Combine(Cache,"ModelScope","hub");
  env["MODELSCOPE_MODULES_CACHE"]=Path.Combine(Cache,"ModelScope","modules");
  env["TORCH_HOME"]=Path.Combine(Cache,"Torch");env["TORCH_EXTENSIONS_DIR"]=Path.Combine(Cache,"Extensions");
  env["TORCHINDUCTOR_CACHE_DIR"]=Path.Combine(Cache,"Inductor");env["TRITON_CACHE_DIR"]=Path.Combine(Cache,"Triton");
  env["CUDA_CACHE_PATH"]=Path.Combine(Cache,"CUDA");env["TIKTOKEN_CACHE_DIR"]=Path.Combine(Cache,"Tiktoken");
  env["NUMBA_CACHE_DIR"]=Path.Combine(Cache,"Numba");env["MPLCONFIGDIR"]=Path.Combine(Cache,"Matplotlib");
  env["GRADIO_ANALYTICS_ENABLED"]="False";env["MPLBACKEND"]="Agg";env["PULSELAB_HOME"]=Home;
  pi.WorkingDirectory=Home;
 }
 internal static string Destination(string dir,string filename,string ext){
  if(!String.Equals(dir,Backups,CI)&&!String.Equals(dir,Exports,CI))throw new IOException("仅可写入备份或导出文件夹。");
  if(ext!=".mp4"&&ext!=".lrc"&&ext!=".srt"&&ext!=".pulse")throw new IOException("格式不受支持。");
  CheckFolder(dir);
  string name=Path.GetFileNameWithoutExtension(filename);
  foreach(char c in Path.GetInvalidFileNameChars())name=name.Replace(c,'_');
  if(name.Length>86)name=name.Substring(0,86);
  name=name.Trim(' ','.');
  if(String.IsNullOrEmpty(name))name="PulseLab";
  if(System.Text.RegularExpressions.Regex.IsMatch(name,@"^(CON|AUX|PRN|NUL|COM[0-9]|LPT[0-9])(\.|$)",System.Text.RegularExpressions.RegexOptions.IgnoreCase))name="_"+name;
  for(int n=0;n<10000;n++){
   string result=Path.Combine(dir,name+(n==0?"":" ("+n+")")+ext);
   if(!Inside(result))throw new IOException("文件必须保存在便携目录内。");
   if(!File.Exists(result)&&!Directory.Exists(result)&&!File.Exists(result+".crdownload"))return result;
  }
  throw new IOException("同名文件过多，请修改名称后重试。");
 }
 // These two managed dependencies are the original Microsoft SDK libraries embedded by
 // the compiler. Nothing is read from a network, a project file or a configurable path.
 const string Core="Microsoft.Web.WebView2.Core", Forms="Microsoft.Web.WebView2.WinForms";
 const string Identity=", Version=1.0.3537.50, Culture=neutral, PublicKeyToken=2a8ab48044d2601e";
 internal const string Release="0.0.9";
 static readonly Lazy<Assembly> SdkCore=new Lazy<Assembly>(()=>EmbeddedSdk(Core,
    "e6c517412c245c0f0d65fc494d4f7bf883eba3cfd7023c3f66cc1fe774ec0a22"));
 static readonly Lazy<Assembly> SdkForms=new Lazy<Assembly>(()=>EmbeddedSdk(Forms,
    "362ede7adc427ff631cd313418d6d331c01eb1f7874a5ca54911130739792145"));
 static string Sha256(Stream stream){
   using(var sha=System.Security.Cryptography.SHA256.Create())
    return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
 }
 static Assembly EmbeddedSdk(string name,string expected){
   using(var stream=typeof(Entry).Assembly.GetManifestResourceStream(name+".dll")){
    if(stream==null||Sha256(stream)!=expected)throw new InvalidDataException("内置组件校验未通过。请重新复制修复版 PulseLab.exe。");
    stream.Position=0;
    using(var reader=new BinaryReader(stream)){
     var dep=Assembly.Load(reader.ReadBytes(checked((int)stream.Length)));
     if(!String.Equals(dep.FullName,name+Identity,CI))throw new FileLoadException("内置 WebView2 组件版本不符。");
     return dep;
    }
   }
 }
 static Assembly Resolve(object sender,ResolveEventArgs a){
   if(String.Equals(a.Name,Core+Identity,CI))return SdkCore.Value;
   if(String.Equals(a.Name,Forms+Identity,CI))return SdkForms.Value;
   return null;
 }
 static void CheckLoader(){
   var loader=Path.Combine(Bin,"WebView2Loader.dll");
   using(var f=File.OpenRead(loader)){
    if(Sha256(f)!="2f965e10aed3b356a408978a0e6d74eb86e3e722dd008fa9ad39f68884479e85")
     throw new InvalidDataException(@"Runtime\Editor\WebView2Loader.dll 与 0.0.4 便携包不匹配。请从原包还原该文件。");
   }
 }
 static string Stage="检查便携目录";
 internal static void StartupIssue(Exception e,string stage){
   var cause=e.GetBaseException();
   bool remote=false;
   int code=e.HResult;
   for(Exception t=e;t!=null;t=t.InnerException){
    if(t.HResult==unchecked((int)0x80131515)||t.Message.IndexOf("loadFromRemoteSources",CI)>=0){remote=true;code=unchecked((int)0x80131515);break;}
   }
   var msg="启动失败 · "+stage+"  (0x"+code.ToString("X8")+")\r\n";
   if(remote)msg+="Windows 拒绝加载被标记为网络来源的组件。请确认启动的是本机文件夹内的修复版 PulseLab.exe。";
   else if(cause is UnauthorizedAccessException)msg+="目录没有写入权限。请将完整程序移至有写入权限的本机文件夹。";
   else if(cause is FileNotFoundException || cause is DirectoryNotFoundException)
     msg+="请确认补丁已放入原版根目录，PulseLab.exe 旁应有完整的 Runtime 文件夹。\r\n"+cause.Message;
   else msg+=cause.Message;
   try{
    string log=Path.Combine(Logs,"startup.log");
    if(Inside(log)){
     CheckFolder(Logs);
     File.AppendAllText(log,DateTime.Now.ToString("s")+"  PulseLab "+Release+"  "+stage+"\r\n"+e+"\r\n",Encoding.UTF8);
     msg+="\r\n\r\n诊断日志  "+log;
    }
   }catch{}
   MessageBox.Show(msg,"PulseLab v"+Release,MessageBoxButtons.OK,MessageBoxIcon.Error);
 }
 [STAThread] public static void Main(){
   bool created;
   using(var m=new Mutex(true,@"Local\PulseLab_Portable_004",out created)){
    if(!created){MessageBox.Show("PulseLab 已在运行，请切换到现有窗口。","PulseLab");return;}
    try{
      Prepare();
      Stage="核对 WebView2 启动组件";
      CheckLoader();
      Stage="载入内置界面组件";
      AppDomain.CurrentDomain.AssemblyResolve+=Resolve;
      Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
      Start();
    }catch(Exception e){StartupIssue(e,Stage);}
   }
 }
 [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
 static void Start(){
    CoreWebView2Environment.SetLoaderDllFolderPath(Bin);
    Stage="初始化主窗口";
    Application.Run(new Studio());
 }
}

// Only the native directory picker supplies the destination folder. No project path is trusted.
internal sealed class VideoPlan {
 internal readonly int W,H,Rate,Count,FrameBytes,BackW,BackH,BackBytes,SoundK;
 internal readonly string Codec,Choice,Speed;
 internal readonly bool Audio,LoopVideo;
 internal readonly double Duration,Bit;
 internal string Kind;
 internal bool Raw,Background;
 internal string LastError="";
 readonly Dict d;
 static string F(double n){return n.ToString("0.######",CultureInfo.InvariantCulture);}
 static string Q(string s){return "\""+s.Replace("\"","")+"\"";}
 double N(string name,double lo,double hi){
  var v=Convert.ToDouble(d[name],CultureInfo.InvariantCulture);
  if(Double.IsNaN(v)||v<lo||v>hi)throw new ArgumentException("请检查导出参数 "+name);
  return v;
 }
 int I(string name,int lo,int hi){var v=N(name,lo,hi);if(v!=(int)v)throw new ArgumentException("需要整数 "+name);return (int)v;}
 string Pick(string k,params string[] values){
  string val=Convert.ToString(d[k]);if(Array.IndexOf(values,val)<0)throw new ArgumentException("不支持的导出选项 "+k);return val;
 }
 internal VideoPlan(Dict input){
  d=input;W=I("w",64,4096);H=I("h",64,4096);
  if(W%2!=0||H%2!=0||W*H>4096*2160)throw new ArgumentException("请使用偶数尺寸，分辨率最高 4096 × 2160。");
  Rate=I("fps",1,60);Duration=N("duration",.01,100000);Count=(int)Math.Ceiling(Duration*Rate);
  FrameBytes=W*H*4;
  Codec=Pick("codec","h264","hevc");Choice=Pick("encoder","auto","nvenc","qsv","amf","cpu");
  Speed=Pick("speed","fast","balanced","quality");Bit=N("bitrate",.15,400);
  Audio=Convert.ToBoolean(d["audio"]);SoundK=I("soundK",64,320);
  Background=Convert.ToBoolean(d["continuous"]);
  LoopVideo=!d.ContainsKey("videoLoop")||Convert.ToBoolean(d["videoLoop"]);
  if(Background){
   BackW=I("bw",1,4096);BackH=I("bh",1,4096);if(BackW*BackH>4096*2160)throw new ArgumentException("背景帧过大。");
   BackBytes=BackW*BackH*4;
  }
 }
 internal string[] Candidates(){
  if(Choice=="auto")return new[]{"nvenc","qsv","amf","cpu"};
  if(Choice=="cpu")return new[]{"cpu"};
  return new[]{Choice,"cpu"};
 }
 internal string Encoder(string kind){return kind=="cpu"?(Codec=="hevc"?"libx265":"libx264"):Codec+"_"+kind;}
 internal string Label(string kind){
  return kind=="cpu"?"CPU · "+Encoder(kind):kind=="nvenc"?"NVIDIA NVENC":kind=="qsv"?"Intel QSV":"AMD AMF";
 }
 string Opts(string kind){
  int n=Speed=="fast"?0:Speed=="balanced"?1:2;
  string opt="-c:v "+Encoder(kind)+" ";
  if(kind=="nvenc")opt+="-preset "+new[]{"p1","p4","p6"}[n]+" -tune hq";
  else if(kind=="amf")opt+="-quality "+new[]{"speed","balanced","quality"}[n];
  else if(kind=="qsv")opt+="-preset "+new[]{"veryfast","medium","slow"}[n];
  else{
   int threads=Math.Max(1,Math.Min(16,Environment.ProcessorCount-1));
   opt+="-preset "+new[]{"ultrafast","veryfast","medium"}[n]+" -threads:v "+threads;
   if(Codec=="hevc")opt+=" -x265-params log-level=error:pools="+threads;
  }
  opt+=" -pix_fmt "+(kind=="cpu"?"yuv420p":"nv12")+" -b:v "+F(Math.Round(Bit*1000))+"k -g "+(Rate*2);
  return opt;
 }
 internal string Probe(string kind){
  return "-hide_banner -loglevel error -nostdin -filter_threads 2 -f lavfi -i color=c=black:s="+W+"x"+H+":r="+Rate+
    " -an -frames:v 2 "+Opts(kind)+" -f null -";
 }
 const string common="-nostdin -hide_banner -nostats -loglevel error ";
 internal string Decode(string video){
  return common+"-threads 4 -filter_threads 3 "+(LoopVideo?"-stream_loop -1 ":"")+"-protocol_whitelist file -format_whitelist mov,mp4,m4a,3gp,3g2,mj2,webm,matroska,avi,asf,mpeg,mpegts,flv,ogg,gif -i "+Q(video)+
      " -map 0:v:0 -an -sn -dn -vf fps="+Rate+":round=up,"+(LoopVideo?"":"tpad=stop_mode=clone:stop=-1,")+"scale="+BackW+":"+BackH+":flags=bicubic,format=rgba -frames:v "+Count+" -threads:v 1 -f rawvideo pipe:1";
 }
 internal string Command(string audio,string part){
  string args=common+"-n -filter_threads "+Math.Max(1,Math.Min(6,Environment.ProcessorCount/2))+
   (Raw?" -f rawvideo -pixel_format rgba -video_size "+W+"x"+H:" -f image2pipe -vcodec mjpeg")+
   " -framerate "+Rate+" -i pipe:0 ";
  if(Audio){
   var filters=new List<string>();
   if(Convert.ToBoolean(d["eq"])){
    string[] hz={"60","250","1000","4000","12000"};
    for(int i=0;i<5;i++){
     string gain=F(N("gain"+i,-12,12));
     filters.Add((i==0?"bass":i==4?"treble":"equalizer")+"=f="+hz[i]+":t=q:w=1:g="+gain);
    }
   }
   filters.Add("volume="+F(N("volume",0,150)/100));
   double head=N("fadeIn",0,60),tail=N("fadeOut",0,60);
   if(head>0)filters.Add("afade=t=in:st=0:d="+F(head));
   if(tail>0)filters.Add("afade=t=out:st="+F(Math.Max(0,Duration-tail))+":d="+F(tail));
   args+="-protocol_whitelist file -i "+Q(audio)+" -map 0:v:0 -map 1:a:0 -af "+Q(String.Join(",",filters))+" -c:a aac -b:a "+SoundK+"k -ar 48000 ";
  }else args+="-an ";
  // The raw stream is full-range RGB. Handle matrix and range explicitly.
  args+="-vf scale=out_color_matrix=bt709:out_range=tv -colorspace bt709 -color_trc bt709 -color_primaries bt709 "+Opts(Kind);
  if(Codec=="hevc")args+=" -tag:v hvc1";
  return args+" -t "+F(Duration)+" -movflags +faststart -f mp4 "+Q(part);
 }
 internal static void ReadFully(Stream s,byte[] dest,int count){
  int pos=0;while(pos<count){int got=s.Read(dest,pos,count-pos);if(got==0)throw new EndOfStreamException("帧数据不完整。");pos+=got;}
 }
 internal static string NewPath(string dir,string name){
  if(!Directory.Exists(dir))throw new IOException("找不到所选导出文件夹，请重新选择。");
  var safe=Path.GetFileNameWithoutExtension(Path.GetFileName(name));
  foreach(char c in Path.GetInvalidFileNameChars())safe=safe.Replace(c,'_');
  if(safe.Length>86)safe=safe.Substring(0,86);
  safe=safe.Trim(' ','.');
  if(safe.Length==0)safe="PulseLab";
  if(System.Text.RegularExpressions.Regex.IsMatch(safe,@"^(CON|AUX|PRN|NUL|COM[0-9]|LPT[0-9])(\.|$)",System.Text.RegularExpressions.RegexOptions.IgnoreCase))safe="_"+safe;
  for(int n=0;n<10000;n++){
   string f=Path.Combine(dir,safe+(n==0?"":" ("+n+")")+".mp4");
   if(!File.Exists(f)&&!Directory.Exists(f)&&!File.Exists(f+".crdownload"))return f;
  }
  throw new IOException("同名文件过多，请修改导出名称。");
 }
}


// WebView2's .NET stream wrapper is sequential. Address fixed regions of the
// shared buffer instead. Copies run on the UI thread while Share owns the memory.
internal sealed class FrameMemory{
 readonly IntPtr start;readonly int capacity;
 internal FrameMemory(IntPtr p,int n){
  if(p==IntPtr.Zero||n<=0)throw new IOException("无法分配共享画面缓冲区。");
  start=p;capacity=n;
 }
 IntPtr At(int offset,int length,byte[] data){
  if(offset<0||length<1||length>data.Length||offset>capacity-length)
    throw new IOException("帧缓冲区大小不匹配。");
  return IntPtr.Add(start,offset);
 }
 public void Read(int offset,byte[] target,int bytes){Marshal.Copy(At(offset,bytes,target),target,0,bytes);}
 public void Write(int offset,byte[] data){Marshal.Copy(data,0,At(offset,data.Length,data),data.Length);}
}


sealed class Studio:Form {
 const string Origin="https://pulselab.example/index.html";
 readonly WebView2 web=new WebView2();
 readonly JavaScriptSerializer js=new JavaScriptSerializer{MaxJsonLength=24*1024*1024};
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode)] static extern uint GetShortPathName(string path,StringBuilder output,uint size);
 static string PythonPath(string path){
  if(Encoding.UTF8.GetByteCount(path)==path.Length)return path;
  var outp=new StringBuilder(4096);uint n=GetShortPathName(path,outp,4096);
  return n>0&&n<4096?outp.ToString():path;
 }
 readonly string engine=Path.Combine(Entry.Bin,"engine"),pyDir=Entry.PythonDir,models=Entry.Models;
 readonly string jobs=Entry.Jobs;
 Run job;bool closing;
 static readonly object logLock=new object();
 static void Log(string text){
  try{lock(logLock)File.AppendAllText(Path.Combine(Entry.Logs,"PulseLab.log"),DateTime.Now.ToString("HH:mm:ss")+" "+text+Environment.NewLine,Encoding.UTF8);}catch{}
 }
 public Studio(){
  Text="PulseLab v"+Entry.Release+"  ·  便携版  ·  音乐可视化工作台";BackColor=Color.FromArgb(21,22,26);
  MinimumSize=new Size(1080,680);Size=new Size(1470,936);StartPosition=FormStartPosition.CenterScreen;
  WindowState=FormWindowState.Maximized;Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
  web.Dock=DockStyle.Fill;web.DefaultBackgroundColor=BackColor;Controls.Add(web);
  FormClosing+=(sender,e)=>{
    if(closing)return;
    if(job!=null&&MessageBox.Show(this,"还有任务正在处理，停止任务并退出？","PulseLab",MessageBoxButtons.YesNo)!=DialogResult.Yes){e.Cancel=true;return;}
    closing=true;if(job!=null)job.Cancel();
  };
 }
 protected override async void OnShown(EventArgs ev){
  base.OnShown(ev);
  try{
   Directory.CreateDirectory(models);Directory.CreateDirectory(jobs);
   foreach(var dir in Directory.GetDirectories(jobs)){
    Guid id;if(Guid.TryParseExact(Path.GetFileName(dir),"N",out id))try{Directory.Delete(dir,true);}catch{}
   }

   var options=new CoreWebView2EnvironmentOptions("--disk-cache-dir="+Q(Entry.BrowserCache)+" --disk-cache-size=134217728 --disable-background-networking --disable-component-update --disable-sync --no-first-run");
   var env=await CoreWebView2Environment.CreateAsync(Entry.WebView,Entry.Profile,options);
   if(!Entry.Inside(env.UserDataFolder))throw new IOException("系统策略更改了便携数据目录，启动已停止。");
   await web.EnsureCoreWebView2Async(env);
   var w=web.CoreWebView2;
   // The previous drive letter may be invalid now.
   w.Profile.DefaultDownloadFolderPath=Entry.Backups;
   w.Settings.AreBrowserAcceleratorKeysEnabled=false;
   w.DownloadStarting+=(o,a)=>{
    try{
     var ext=Path.GetExtension(a.ResultFilePath).ToLowerInvariant();
     var op=a.DownloadOperation;
     if(ext!=".pulse"&&ext!=".lrc"&&ext!=".srt"){a.Cancel=true;return;}
     var path=Entry.Destination(ext==".pulse"?Entry.Backups:Entry.Exports,a.ResultFilePath,ext);
     a.ResultFilePath=path;a.Handled=true;
     op.StateChanged+=(sender,e)=>{
      if(closing)return;
      if(op.State==CoreWebView2DownloadState.Completed)Post(new {@event="saved",message=(ext==".pulse"?"已备份到 Projects\\Backups\\":"已保存到 Exports\\")+Path.GetFileName(path)});
      else if(op.State==CoreWebView2DownloadState.Interrupted)Post(new {@event="saved",message="写入中断，请检查便携目录的可用空间。"});
     };
    }catch(Exception x){a.Cancel=true;Log(x.ToString());Post(new {@event="saved",message="保存失败，请检查文件名和目录权限。"});}
   };
   w.Settings.AreDefaultContextMenusEnabled=false;w.Settings.AreDevToolsEnabled=false;
   w.Settings.AreHostObjectsAllowed=false;w.Settings.IsStatusBarEnabled=false;w.Settings.IsZoomControlEnabled=false;
   w.SetVirtualHostNameToFolderMapping("pulselab.example",Path.Combine(Entry.Bin,"app"),CoreWebView2HostResourceAccessKind.DenyCors);
   w.NavigationStarting+=(o,a)=>{if(a.Uri!=Origin||a.NavigationKind==CoreWebView2NavigationKind.Reload&&job!=null)a.Cancel=true;};
   w.NewWindowRequested+=(o,a)=>a.Handled=true;
   w.PermissionRequested+=(o,a)=>a.State=CoreWebView2PermissionState.Deny;
   w.WebMessageReceived+=OnMessage;
   w.ContainsFullScreenElementChanged+=(o,a)=>{FormBorderStyle=w.ContainsFullScreenElement?FormBorderStyle.None:FormBorderStyle.Sizable;WindowState=FormWindowState.Maximized;};
   w.NavigationCompleted+=async(o,a)=>{
     if(closing||!a.IsSuccess||w.Source!=Origin)return;
     try{await w.ExecuteScriptAsync("var verTag=document.querySelector('.logo .version'); if(verTag)verTag.textContent='v"+Entry.Release+" · 便携版';");}
     catch(Exception x){if(!closing)Log(x.ToString());}
   };
   w.Navigate(Origin);
  }catch(Exception e){
   Log(e.ToString());
   Entry.StartupIssue(e,"初始化 WebView2 编辑器");
   Close();
  }
 }
 void Post(object o){if(!closing&&!IsDisposed&&web.CoreWebView2!=null)web.CoreWebView2.PostWebMessageAsJson(js.Serialize(o));}
 static string S(Dict d,string k){return d.ContainsKey(k)?Convert.ToString(d[k],CultureInfo.InvariantCulture):"";}
 static double Num(Dict d,string key,double min,double max){
   double v=Convert.ToDouble(d[key],CultureInfo.InvariantCulture);
   if(double.IsNaN(v)||v<min||v>max)throw new Exception("参数超出范围");return v;
 }
 static string F(double n){return n.ToString("0.######",CultureInfo.InvariantCulture);}
 static string Q(string s){return "\""+s.Replace("\"","")+"\"";}
 void Progress(Run r,string text,double pct=0,Dict detail=null){
  if(closing)return;
  try{BeginInvoke((Action)(()=>{if(job==r&&!r.Stop)Post(new {@event="progress",message=text,progress=pct,detail,key=r.Key});}));}catch(InvalidOperationException){}
 }
 public sealed class Run {
  public readonly string Key=Guid.NewGuid().ToString("N");
  public string Folder,Marker,OutFile,PartFile;
  public bool Movie,Prepare,Running,OnlyModels;
  public Dict Settings;public volatile bool Stop;
  public FileStream Source;public Process Child;
  public string Error;
  [DllImport("kernel32.dll",CharSet=CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr security,string name);
  [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr h,IntPtr process);
  [DllImport("kernel32.dll")] static extern bool TerminateJobObject(IntPtr h,uint status);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
  IntPtr group;
  public void Attach(Process p){
   Child=p;Watch(p);
  }
  public void Watch(Process p){
   if(group==IntPtr.Zero)group=CreateJobObject(IntPtr.Zero,null);
   if(group!=IntPtr.Zero)try{AssignProcessToJobObject(group,p.Handle);}catch{}
  }
  public VideoPlan Plan;
  public CoreWebView2SharedBuffer Share;
  public Stream Pipe;public FrameMemory View;
  public FileStream VideoSource;
  public Process Decoder;
  public Task<byte[]> BgNext;
  public Task Writing;
  public Stopwatch Elapsed;
  public byte[] Packet;
  public void CloseShare(){
   View=null;
   try{Share?.Dispose();}catch{}Share=null;Packet=null;
  }
  public void StopDecoder(){
   var p=Decoder;Decoder=null;
   if(p!=null){
    try{if(!p.HasExited)p.Kill();}catch{}
    try{p.Dispose();}catch{}
   }
   BgNext=null;
  }
  public int Frames;
  public Run(string jobs,Dict settings){
   Settings=settings;Folder=Path.Combine(jobs,Key);
   Directory.CreateDirectory(Folder);
   Source=new FileStream(Path.Combine(Folder,"source.audio"),FileMode.CreateNew,FileAccess.Write,FileShare.None,65536,true);
  }
  public void Cancel(){
    Stop=true; if(group!=IntPtr.Zero)TerminateJobObject(group,1);
    try{var p=Child;if(p!=null&&!p.HasExited)p.Kill();}catch{}
    StopDecoder();
    if(!Running)Clean();
  }
  public void Clean(){
    StopDecoder();CloseShare();
    try{VideoSource?.Dispose();}catch{}
    if(Movie&&Child!=null){
     try{Child.WaitForExit(1800);}catch{}
     try{Child.Dispose();}catch{} Child=null;
    }
    if(group!=IntPtr.Zero){CloseHandle(group);group=IntPtr.Zero;}
    try{Source?.Dispose();}catch{}
    try{if(!String.IsNullOrEmpty(PartFile)&&File.Exists(PartFile))File.Delete(PartFile);}catch{}
    try{Directory.Delete(Folder,true);}catch{}
  }
  public void Check(){if(Stop)throw new Exception("已取消");}
 }
 static readonly string[] WeightDirs={"","Qwen3-ASR-1.7B","Qwen3-ForcedAligner-0.6B","SOFA"};
 public sealed class FileEntry {
  public string name {get;set;}
  public string remote {get;set;}
  public long size {get;set;}
  public string sha256 {get;set;}
 }
 public sealed class Group {
  public string id {get;set;}
  public string folder {get;set;}
  public string title {get;set;}
  public string purpose {get;set;}
  public Dictionary<string,string> links {get;set;}
  public FileEntry[] files {get;set;}
 }
 Group[] Registry(){
  var path=Path.Combine(Entry.Bin,"app","models.json");
  if(!Entry.Inside(path)||!File.Exists(path))throw new IOException("补丁不完整，请将 Runtime 目录合并至 PulseLab.exe 旁。");
  var catalog=js.Deserialize<Group[]>(File.ReadAllText(path,Encoding.UTF8));
  foreach(var g in catalog)if(Array.IndexOf(WeightDirs,g.folder)<0)throw new InvalidDataException("模型子目录无效");
  return catalog;
 }
 string WeightFile(Group g,string name){
  var p=Path.Combine(models,g.folder,name);
  if(Path.GetFileName(name)!=name||!Entry.Inside(p))throw new IOException("模型路径无效");
  return p;
 }
 static long Bytes(string p){return File.Exists(p)?new FileInfo(p).Length:0;}
 object Status(){
   var files=new Dictionary<string,object>();
   var groups=Registry();
   foreach(var g in groups)foreach(var f in g.files){
     var target=WeightFile(g,f.name);
     var alias=g.id=="bs"&&!File.Exists(target)&&File.Exists(WeightFile(g,f.remote));
     var actual=alias?WeightFile(g,f.remote):target;
     files[g.id+"/"+f.name]=new{size=Bytes(actual),partial=Bytes(WeightFile(g,f.name+".part")),alias};
   }
   return new{models,files,groups,free=new DriveInfo(Path.GetPathRoot(Entry.Home)).AvailableFreeSpace};
 }
 void ModelAction(Dict d) {
  string cmd=S(d,"action"),gid=S(d,"group"),source=S(d,"source"),name=S(d,"file");
  foreach(var g in Registry())if(g.id==gid){
    if(cmd=="folder"||cmd=="copyPath"){
      string target=Path.Combine(models,g.folder);
      Entry.CheckFolder(target);
      if(cmd=="folder")Process.Start(new ProcessStartInfo(target){UseShellExecute=true,Verb="open"});
      else Clipboard.SetText(target);
      return;
    }
    foreach(var f in g.files)if(f.name==name&&g.links.ContainsKey(source)){
      string url=g.links[source]+f.remote;
      Uri u=new Uri(url);
      if(u.Scheme!="https"||!u.IsDefaultPort||u.UserInfo.Length>0||
        Array.IndexOf(new[]{"modelscope.cn","hf-mirror.com","huggingface.co","openaipublic.azureedge.net","github.com"},u.Host)<0)
        throw new IOException("下载地址无效");
      if(cmd=="open")Process.Start(new ProcessStartInfo(u.AbsoluteUri){UseShellExecute=true});
      else if(cmd=="copy")Clipboard.SetText(u.AbsoluteUri);
      else throw new IOException("无效操作");
      return;
    }
  }
  throw new IOException("文件不在模型清单内。");
 }
 Run Begin(Dict d,bool movie,bool only=false){
  if(job!=null)throw new Exception("上一项任务尚未结束。");
  string model=movie?"movie":S(d,"model"),dev=movie?"cpu":S(d,"device");
  if(!movie&&(Array.IndexOf(new[]{"qwen","large-v3","small"},model)<0||(dev!="cpu"&&dev!="gpu")))throw new Exception("不支持的推理设置");
  bool split=!movie&&Convert.ToBoolean(d["split"]);
  string marker=Path.Combine(Entry.Config,(movie?"ready4-":"ready5-")+model+"-"+dev+(split?"-split":"")+".ok");
  bool need=only||!File.Exists(marker)||!File.Exists(Path.Combine(pyDir,"python.exe"));
  if(movie)need|=Entry.Encoder()==null;
  else {
   if(Array.IndexOf(new[]{"ms","mirror","hf","local"},S(d,"hub"))<0)throw new Exception("不支持的模型来源。");
   if(split)need|=!File.Exists(Path.Combine(models,"bs-lean.onnx"));
   foreach(var g in Registry()){
    if(g.id=="sofa"?!(d.ContainsKey("sofa")&&Convert.ToBoolean(d["sofa"])):g.id=="bs"?!split:model=="qwen"?(g.id!="asr"&&g.id!="align"):g.id!=model)continue;
    foreach(var f in g.files){
     var path=WeightFile(g,f.name);
     if(g.id=="bs"&&!File.Exists(path))path=WeightFile(g,f.remote);
     if(Bytes(path)!=f.size)need=true;
    }
   }
  }
  if(!movie && !only && (!File.Exists(Path.Combine(engine,"lyric_sync.py")) || !File.Exists(Path.Combine(engine,"mandarin.json.gz"))))
    throw new IOException("缺少歌词校对文件，请把更新包内的 Runtime 目录完整合并到程序目录。");
  string outFile=null;
  Entry.CheckFolder(jobs);Entry.CheckFolder(models);
  if(need&&!only){
    var msg=movie?"首次导出需联网获取 FFmpeg 编码组件，存入 Runtime\\Python。":"程序会先校验并复用本地文件。缺少的组件将按需下载，可能需要数 GB 空间。\n建议在程序所在盘预留 25 GB 以上可用空间。";
    if(MessageBox.Show(this,msg+"\n便携目录  "+Entry.Home+"\n\n音频只在本机处理。继续吗？","PulseLab · 准备组件",MessageBoxButtons.OKCancel,MessageBoxIcon.Information)!=DialogResult.OK)throw new Exception("已取消");
  }
  d["onlyModels"]=only;d["reuse"]=!need;
  if(!need&&!movie)d["hub"]="local";
  d["model"]=model;d["device"]=dev;d.Remove("root");
  Run r=new Run(jobs,d){Movie=movie,OnlyModels=only,Prepare=need,Marker=marker,OutFile=outFile};
  try{File.WriteAllText(Path.Combine(r.Folder,"job.json"),js.Serialize(d),new UTF8Encoding(false));}
  catch{r.Clean();throw;}
  return job=r;
 }


 static ProcessStartInfo Info(string exe,string args){
  var info=new ProcessStartInfo{FileName=exe,Arguments=args,UseShellExecute=false,CreateNoWindow=true,
     RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
  Entry.ChildEnvironment(info);return info;
 }
 async Task Python(Run r,string file,string args){
  r.Check();
  var pi=Info(file=="setup.py"&&r.Movie?Path.Combine(pyDir,"python.exe"):PythonPath(Path.Combine(pyDir,"python.exe")),"-I -B -X utf8 -u "+Q(Path.Combine(engine,file))+" "+args);
  pi.WorkingDirectory=pyDir;
  using(var p=new Process{StartInfo=pi}){
   r.Error="";
   p.OutputDataReceived+=(o,e)=>{
    if(String.IsNullOrEmpty(e.Data))return;
    if(e.Data.StartsWith("PL:")){
     try{var d=new JavaScriptSerializer().Deserialize<Dict>(e.Data.Substring(3));Progress(r,S(d,"message"),Num(d,"progress",0,100),d);}catch{}
    }else if(e.Data.StartsWith("ERR:"))r.Error=e.Data.Substring(4);
    else if(e.Data.Contains("Downloading")||e.Data.StartsWith("Collecting"))Progress(r,"准备组件 · "+e.Data.Trim().Substring(0,Math.Min(e.Data.Trim().Length,62)));
    else if(e.Data.Contains("ERROR:"))Log(e.Data);
   };
   p.ErrorDataReceived+=(o,e)=>{if(!String.IsNullOrEmpty(e.Data)&&!e.Data.Contains("%|"))Log(e.Data);};
   r.Check();p.Start();r.Attach(p);
   p.BeginOutputReadLine();p.BeginErrorReadLine();
   await Task.Run(()=>p.WaitForExit());
   r.Child=null;r.Check();
   if(p.ExitCode!=0){
    if(!r.OnlyModels&&(file=="setup.py"||String.IsNullOrEmpty(r.Error)))File.Delete(r.Marker);
    throw new Exception((String.IsNullOrEmpty(r.Error)?"本机进程未正常完成，请检查内存和磁盘空间。":r.Error)+" 日志位于 Logs\\PulseLab.log");
   }
  }
 }
 async Task Ready(Run r){
  r.Source.Dispose();
  if(!r.Prepare&&r.Movie)return;
  Progress(r,"初始化独立 Python 运行环境");
  if(!File.Exists(Path.Combine(pyDir,"python.exe")))throw new IOException("缺少便携 Python 运行环境，请重新解压。");
  r.Check();
  await Python(r,"setup.py",Q(r.Folder));
  if(r.OnlyModels||!r.Prepare)return;
  if(!r.Movie&&Convert.ToBoolean(r.Settings["split"])){
   Progress(r,"准备分块人声分离模型");
   await Python(r,"optimize.py","");
  }
  r.Check();File.WriteAllText(r.Marker,"OK");
 }
 async Task<object> Recognize(Run r){
  await Ready(r);
  if(r.OnlyModels)return true;
  if(Convert.ToBoolean(r.Settings["split"]))await Python(r,"process.py","split "+Q(r.Folder));
  await Python(r,"process.py","asr "+Q(r.Folder));
  if(r.Settings.ContainsKey("sofa")&&Convert.ToBoolean(r.Settings["sofa"])){
    await Python(r,"sofa.py",Q(r.Folder));
  }
  return js.DeserializeObject(File.ReadAllText(Path.Combine(r.Folder,"result.json"),Encoding.UTF8));
 }
 string movieDir=Entry.Exports,lastMovieDir;
 bool choosing;
 object ExportLocation(bool cancelled=false){
  long free=-1;
  try{free=new DriveInfo(Path.GetPathRoot(movieDir)).AvailableFreeSpace;}catch{}
  return new{path=movieDir,free,isDefault=String.Equals(movieDir,Entry.Exports,StringComparison.OrdinalIgnoreCase),cancelled};
 }
 async Task<object> SelectExportDir(){
  if(choosing||job!=null)throw new Exception("请先结束当前任务。");
  choosing=true;
  try{
   await Task.Yield(); // Leave the WebView2 callback before opening a modal native dialog.
   using(var picker=new FolderBrowserDialog{Description="选择 MP4 保存位置",SelectedPath=movieDir,ShowNewFolderButton=true}){
    if(picker.ShowDialog(this)!=DialogResult.OK)return ExportLocation(true);
    string selected=Path.GetFullPath(picker.SelectedPath);
    if(!Directory.Exists(selected))throw new IOException("请选择可用的文件夹。");
    movieDir=selected;
   }
   return ExportLocation();
  }finally{choosing=false;}
 }
 object BeginMovie(Dict d){
  if(choosing)throw new Exception("请先选定保存位置。");
  var plan=new VideoPlan(d);
  string folder=movieDir;
  if(folder==Entry.Exports)Entry.CheckFolder(folder);
  string target=VideoPlan.NewPath(folder,S(d,"name"));
  using(var f=new FileStream(Path.Combine(folder,".pl-"+Guid.NewGuid().ToString("N")),FileMode.CreateNew,FileAccess.Write,FileShare.None,1024,FileOptions.DeleteOnClose))f.WriteByte(0);
  var r=Begin(d,true);
  try{
   r.OutFile=target;r.Plan=plan;
   if(S(d,"transport")=="shared"){
    try{
     int size=Math.Max(4*1024*1024,checked(2*plan.FrameBytes+plan.BackBytes));
     var core=web.CoreWebView2;
     r.Share=core.Environment.CreateSharedBuffer((ulong)size);
     r.View=new FrameMemory(r.Share.Buffer,checked((int)r.Share.Size));
     r.Packet=new byte[Math.Max(4*1024*1024,plan.FrameBytes)];
     core.PostSharedBufferToScript(r.Share,CoreWebView2SharedBufferAccess.ReadWrite,js.Serialize(new{key=r.Key,mode="export",size}));
    }catch(Exception e){r.CloseShare();Log("Shared frame fallback: "+e.Message);}
   }
   return new{key=r.Key,shared=r.View!=null,file=Path.GetFileName(target),dir=folder};
  }catch{r.Cancel();job=null;throw;}
 }
 async Task ImportMedia(Run r,Dict d){
  bool video=S(d,"media")=="video";
  if(r.View==null||r.Child!=null||!r.Movie)throw new IOException("媒体传输不可用。");
  if(video&&r.VideoSource==null)r.VideoSource=new FileStream(Path.Combine(r.Folder,"source.video"),FileMode.CreateNew,FileAccess.Write,FileShare.None,65536,true);
  var output=video?r.VideoSource:r.Source;
  int n=(int)Num(d,"size",1,4194304);
  r.View.Read(0,r.Packet,n);
  await output.WriteAsync(r.Packet,0,n);
 }
 async Task<bool> CanEncode(Run r,string exe,string kind){
  var plan=r.Plan;string error="";
  var p=new Process{StartInfo=Info(exe,plan.Probe(kind))};
  p.ErrorDataReceived+=(o,e)=>{if(!String.IsNullOrEmpty(e.Data)&&error.Length<300)error+=e.Data+" ";};
  bool ok=false;
  try{
   p.Start();r.Attach(p);p.BeginErrorReadLine();p.BeginOutputReadLine();
   ok=await Task.Run(()=>{
    if(!p.WaitForExit(9000)){try{p.Kill();}catch{}return false;}
    p.WaitForExit();return p.ExitCode==0;
   });
  }catch(Exception ex){error=ex.Message;}
  finally{r.Child=null;p.Dispose();}
  r.Check();
  if(!ok)Log("Encoder probe "+plan.Encoder(kind)+": "+error);
  return ok;
 }
 async Task ChooseCodec(Run r,string exe){
  var v=r.Plan;
  foreach(var kind in v.Candidates()){
   r.Check();
   Progress(r,"正在测试 "+v.Label(kind)+" · "+v.W+" × "+v.H,4);
   if(await CanEncode(r,exe,kind)){v.Kind=kind;return;}
  }
  throw new IOException("所选参数没有可用的编码器，请换用 H.264 或降低分辨率。");
 }
 static Task<byte[]> ReadVideo(Process decoder,byte[] data){
  return Task.Run(()=>{VideoPlan.ReadFully(decoder.StandardOutput.BaseStream,data,data.Length);return data;});
 }
 async Task NextVideo(Run r,int pos){
  if(!r.Plan.Background)return;
  try{
   var fetch=r.BgNext;
   if(!fetch.IsCompleted&&await Task.WhenAny(fetch,Task.Delay(20000))!=fetch)throw new TimeoutException("视频解码超时");
   byte[] bytes=await fetch;r.Check();
   r.View.Write(2*r.Plan.FrameBytes,bytes);
   r.BgNext=pos+1<r.Plan.Count?ReadVideo(r.Decoder,bytes):null;
  }catch(Exception e){
   r.Check();Log("Background fallback: "+e.Message);r.StopDecoder();r.Plan.Background=false;
  }
 }
 async Task<object> EncodeStart(Run r,Dict input){
  var v=r.Plan;
  v.Raw=r.View!=null&&Convert.ToBoolean(input["raw"]);
  v.Background=v.Background&&v.Raw&&r.VideoSource!=null;
  if(r.VideoSource!=null)r.VideoSource.Dispose();
  if(!v.Raw)r.CloseShare();
  await Ready(r);r.Check();
  string exe=Entry.Encoder();
  if(String.IsNullOrEmpty(exe)){File.Delete(r.Marker);throw new Exception("编码器未就绪，请重试。");}
  await ChooseCodec(r,exe);r.Check();
  r.PartFile=Path.Combine(Path.GetDirectoryName(r.OutFile),"."+r.Key+".part.mp4");
  var args=v.Command(Path.Combine(r.Folder,"source.audio"),r.PartFile);
  Log("Export "+v.W+"x"+v.H+" @ "+v.Rate+" / "+v.Encoder(v.Kind)+" / "+(v.Raw?"shared RGBA":"JPEG")+" / "+v.Speed+" / "+v.Count+" frames");
  if(v.Background){
   try{
    var decode=Info(exe,v.Decode(Path.Combine(r.Folder,"source.video")));
    var decoder=r.Decoder=new Process{StartInfo=decode};
    decoder.ErrorDataReceived+=(o,e)=>{if(!String.IsNullOrWhiteSpace(e.Data))Log("Decode: "+e.Data);};
    decoder.Start();r.Watch(decoder);decoder.BeginErrorReadLine();
    r.BgNext=ReadVideo(decoder,new byte[v.BackBytes]);
    await NextVideo(r,0);
   }catch(Exception e){r.Check();r.StopDecoder();v.Background=false;Log("Background fallback: "+e.Message);}
  }
  r.Check();
  var info=Info(exe,args);info.RedirectStandardInput=true;
  var proc=new Process{StartInfo=info};
  proc.ErrorDataReceived+=(o,e)=>{if(!String.IsNullOrWhiteSpace(e.Data)){v.LastError=e.Data;Log("Encode: "+e.Data);}};
  proc.Start();r.Attach(proc);proc.BeginErrorReadLine();proc.BeginOutputReadLine();
  r.Pipe=proc.StandardInput.BaseStream;
  r.Elapsed=Stopwatch.StartNew();
  return new{count=v.Count,label=v.Label(v.Kind),encoder=v.Encoder(v.Kind),cpu=v.Kind=="cpu",fallback=v.Kind=="cpu"&&v.Choice!="cpu",raw=v.Raw,background=v.Background};
 }
 static Exception PipeError(Run r){
  string detail=r.Plan.LastError??"";
  if(detail.IndexOf("No space",StringComparison.OrdinalIgnoreCase)>=0)return new IOException("保存位置空间不足，请选择其他文件夹。");
  return new IOException(r.Plan.Label(r.Plan.Kind)+" 编码中断。请检查输出盘剩余空间，或更换编码器后重试。");
 }
 async Task Drain(Run r){
  if(r.Writing==null)return;
  try{await r.Writing;}catch{r.Check();throw PipeError(r);}
  r.Check();r.Writing=null;
 }
 async Task<object> VideoFrame(Run r,Dict d){
  var v=r.Plan;
  if(r.Child==null||r.Pipe==null||r.Frames>=v.Count||Convert.ToInt32(d["index"])!=r.Frames)throw new IOException("导出帧顺序异常。");
  await Drain(r);r.Check();
  byte[] b;
  int n;
  if(v.Raw){
   n=v.FrameBytes;b=r.Packet;r.View.Read((r.Frames&1)*n,b,n);
  }else{
   b=Convert.FromBase64String(S(d,"data"));n=b.Length;
  }
  Stream pipe=r.Pipe;
  // One bounded write in flight. The following render overlaps it. Never queue the whole song.
  r.Writing=Task.Run(()=>pipe.Write(b,0,n));r.Frames++;
  if(v.Background&&r.Frames<v.Count)await NextVideo(r,r.Frames);
  return v.Background;
 }
 async Task<string> FinishVideo(Run r){
  var p=r.Child;
  if(p==null||r.Frames!=r.Plan.Count)throw new IOException("视频帧未全部提交，已停止导出。");
  await Drain(r);r.Check();r.StopDecoder();
  r.Pipe.Close();
  await Task.Run(()=>p.WaitForExit());r.Check();
  if(p.ExitCode!=0||!File.Exists(r.PartFile)||new FileInfo(r.PartFile).Length==0)throw PipeError(r);
  p.Dispose();r.Child=null;
  string dir=Path.GetDirectoryName(r.OutFile);
  if(!Directory.Exists(dir))throw new IOException("保存目录已移除，请重新选择。");
  if(File.Exists(r.OutFile)||Directory.Exists(r.OutFile))r.OutFile=VideoPlan.NewPath(dir,S(r.Settings,"name"));
  File.Move(r.PartFile,r.OutFile);
  r.PartFile=null;lastMovieDir=dir;r.Elapsed.Stop();
  Log("Completed "+r.Frames+" frames in "+F(r.Elapsed.Elapsed.TotalSeconds)+" s / "+r.Plan.Encoder(r.Plan.Kind));
  return r.OutFile;
 }

 async void OnMessage(object sender,CoreWebView2WebMessageReceivedEventArgs args){
  if(args.Source!=Origin||closing)return;
  int id=0;Run r=null;bool release=false;
  try{
   var d=js.Deserialize<Dict>(args.WebMessageAsJson);
   id=Convert.ToInt32(d["id"]);string op=S(d,"op");
   if(op=="movieLocation"){Post(new{id,result=ExportLocation()});return;}
   if(op=="movieSelect"){var place=await SelectExportDir();Post(new{id,result=place});return;}
   if(op=="movieDefault"){
    if(job!=null||choosing)throw new Exception("导出设置正在使用。");
    movieDir=Entry.Exports;Entry.CheckFolder(movieDir);Post(new{id,result=ExportLocation()});return;
   }
   if(op=="movieOpen"){
    if(String.IsNullOrEmpty(lastMovieDir)||!Directory.Exists(lastMovieDir))throw new IOException("导出文件夹不可用。");
    Process.Start(new ProcessStartInfo(lastMovieDir){UseShellExecute=true,Verb="open"});
    Post(new{id,result=true});return;
   }
   if(op=="storage"){
    var disk=new DriveInfo(Path.GetPathRoot(Entry.Home));
    Post(new{id,result=new{root=Entry.Home,free=disk.AvailableFreeSpace}});return;
   }
   if(op=="folder"){
    string dir;
    if(!Entry.Folders.TryGetValue(S(d,"folder"),out dir))throw new Exception("未知的工作目录。");
    Entry.CheckFolder(dir);
    Process.Start(new ProcessStartInfo(dir){UseShellExecute=true,Verb="open"});
    Post(new{id,result=true});return;
   }
   if(op=="modelState"){Post(new{id,result=Status()});return;}
   if(op=="modelAction"){ModelAction(d);Post(new{id,result=true});return;}
   if(op=="movieBegin"){
    await Task.Yield();if(closing)return;
    var reply=BeginMovie(d);Post(new{id,result=reply});return;
   }
   if(op=="begin"||op=="modelsBegin"){
    var newRun=Begin(d,false,op=="modelsBegin");Post(new{id,result=newRun.Key});return;
   }
   if(job==null||job.Key!=S(d,"key"))throw new Exception("已取消");
   r=job;
   object result=true;
   if(op=="cancel"){r.Cancel();if(!r.Running)release=true;}
   else {
    if(r.Running)throw new Exception("引擎正在处理上一步。");
    r.Check();r.Running=true;
    try{
      if(op=="append"&&!r.OnlyModels){
       var buf=Convert.FromBase64String(S(d,"data"));
       if(buf.Length>524288||r.Source.Length+buf.Length>2147483648L)throw new Exception("音频过大。");
       await r.Source.WriteAsync(buf,0,buf.Length);
      }else if(op=="run"&&!r.Movie){release=true;result=await Recognize(r);}
      else if(op=="importBlock"&&r.Movie){await ImportMedia(r,d);}
      else if(op=="encode"&&r.Movie&&r.Plan.Kind==null){result=await EncodeStart(r,d);}
      else if(op=="frame"&&r.Movie){result=await VideoFrame(r,d);
      }else if(op=="finish"&&r.Movie){release=true;result=await FinishVideo(r);}
      else throw new Exception("不支持的操作。");
    }finally{r.Running=false;if(r.Stop)release=true;}
   }
   Post(new{id,result});
  }catch(Exception ex){
   if(r!=null&&!r.Running){r.Cancel();release=true;}
   if(ex.Message!="已取消")Log(ex.ToString());
   Post(new{id,error=r!=null&&r.Stop&&ex is OperationCanceledException?"已取消":ex.Message});
  }finally{if(release&&r!=null){r.Clean();if(job==r)job=null;}}
 }
}

