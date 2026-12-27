using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
class BuildIcon {
  static void Main(string[] args){
    using(var img=new Bitmap(64,64))
    using(var g=Graphics.FromImage(img))
    using(var navy=new SolidBrush(Color.FromArgb(8,18,34)))
    using(var red=new SolidBrush(Color.FromArgb(244,42,70)))
    using(var font=new Font("Arial",30,FontStyle.Bold,GraphicsUnit.Pixel))
    using(var fmt=new StringFormat()){
      g.SmoothingMode=SmoothingMode.AntiAlias;
      g.FillEllipse(navy,1,1,62,62);
      g.FillPie(red,3,3,58,58,200,140);
      g.FillEllipse(navy,5,7,54,54);
      g.TranslateTransform(30,32);
      g.RotateTransform(-9);
      fmt.Alignment=fmt.LineAlignment=StringAlignment.Center;
      g.DrawString("27",font,Brushes.White,new PointF(1,0),fmt);
      g.FillRectangle(red,-12,16,26,3);
      using(var icon=Icon.FromHandle(img.GetHicon()))
      using(var file=File.Create(args[0]))icon.Save(file);
    }
  }
}