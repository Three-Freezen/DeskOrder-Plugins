using System;
using System.IO;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using DeskOrder.PluginApi;

namespace IntegrationDemo;

/// <summary>
/// 数据源插件示例（API v4）：不画界面，只向宿主注册两个「当前正在播放」的媒体源。
/// 播放器的属性面板「数据源」下拉里选中其中一个后，播放器就改用这里返回的快照渲染
/// （标题 / 歌手 / 专辑 / 封面 / 播放状态），不再跟随系统媒体会话。
///
/// 两个源：
/// <list type="bullet">
/// <item><c>demo</c>「演示播放器」：3 首内置演示曲，按墙钟每 10 秒切一首，带 96×96 现生成的封面；</item>
/// <item><c>static</c>「固定示例」：永远返回同一帧暂停画面，演示最小实现。</item>
/// </list>
/// </summary>
public sealed class IntegrationDemoPlugin : IDeskOrderPlugin
{
    /// <summary>数据源描述符里的 id：插件内唯一，只允许 [a-z0-9._-]；最终键是 &lt;pluginId&gt;/&lt;id&gt;。</summary>
    const string DemoSourceId = "demo";
    const string StaticSourceId = "static";

    /// <summary>demo 源每 10 秒切一首（索引按墙钟秒数算，与播放器心跳无关）。</summary>
    const int TrackSeconds = 10;

    /// <summary>演示曲的「唱片时长」：固定 3:00，位置只走前 10 秒。</summary>
    static readonly TimeSpan SongDuration = TimeSpan.FromMinutes(3);

    static readonly string[] Titles = { "Neon Skyline", "Paper Planes", "Sunrise Loop" };
    static readonly string[] Albums = { "Demo Sessions", "Demo Sessions", "Demo Sessions" };
    const string DemoArtist = "DeskOrder Demo";
    const string DemoSourceApp = "DeskOrder Demo";

    /// <summary>封面配色（每首一支）：底色 + 斜带 + 色块都用同一族颜色，96×96 也认得出来。</summary>
    static readonly Color[] CoverBase =
    {
        Color.FromRgb(0x1E, 0x3A, 0x6E),   // 深夜蓝
        Color.FromRgb(0x6E, 0x2A, 0x1E),   // 落日橙
        Color.FromRgb(0x1E, 0x5A, 0x3C),   // 晨光绿
    };

    static readonly Color[] CoverAccent =
    {
        Color.FromRgb(0x7C, 0xF5, 0xFF),
        Color.FromRgb(0xFF, 0xB5, 0x6C),
        Color.FromRgb(0x9C, 0xF5, 0xC0),
    };

    IPluginHost? _host;

    /// <summary>
    /// 预生成的封面字节（3 首各一张）。<see cref="PluginMediaSourceDescriptor.Poll"/> 由宿主在
    /// **后台线程**调用，不能在那里碰 WPF 成像对象；在 Initialize（UI 线程）里生成一次，
    /// Poll 只返回这份普通 byte[]。
    /// </summary>
    byte[]?[] _artworks = new byte[]?[Titles.Length];

    public void Initialize(IPluginHost host)
    {
        _host = host;

        for (int i = 0; i < _artworks.Length; i++) _artworks[i] = CreateArtwork(i);

        host.Integrations.RegisterMediaSource(new PluginMediaSourceDescriptor
        {
            Id = DemoSourceId,
            DisplayName = "演示播放器",
            Description = "3 首内置演示曲，每 10 秒切一首，带自动生成的封面",
            Poll = PollDemo,
        });
        host.Integrations.RegisterMediaSource(new PluginMediaSourceDescriptor
        {
            Id = StaticSourceId,
            DisplayName = "固定示例",
            Description = "永远返回同一帧暂停画面的最小实现",
            Poll = PollStatic,
        });

        host.Log.Info($"integration demo registered 2 media sources, api v{host.ApiVersion}");
    }

    public void Shutdown()
    {
        // 没有后台任务 / 定时器 / 窗口要收：数据源由宿主在卸载时自动移除。
        _host = null;
    }

    /// <summary>demo 源：每 10 秒切一首，位置走当前这 10 秒窗口（0..9 秒），时长固定 3:00。</summary>
    PluginMediaSnapshot? PollDemo()
    {
        long second = DateTime.Now.Ticks / TimeSpan.TicksPerSecond;
        int index = (int)((second / TrackSeconds) % Titles.Length);
        return new PluginMediaSnapshot
        {
            Title = Titles[index],
            Artist = DemoArtist,
            Album = Albums[index],
            SourceApp = DemoSourceApp,
            IsPlaying = true,
            Position = TimeSpan.FromSeconds(second % TrackSeconds),
            Duration = SongDuration,
            Artwork = _artworks[index],
        };
    }

    /// <summary>static 源：固定一帧暂停画面，用来验证「同一份最简实现」也能被宿主接住。</summary>
    static PluginMediaSnapshot? PollStatic() => new()
    {
        Title = "Demo Track",
        Artist = "DeskOrder",
        Album = "",
        SourceApp = DemoSourceApp,
        IsPlaying = false,
        Position = TimeSpan.Zero,
        Duration = TimeSpan.FromMinutes(1),
        Artwork = null,
    };

    /// <summary>
    /// 现生成一张 96×96 封面 PNG：纯色底 + 一条斜带 + 一个色块（不依赖任何素材文件）。
    /// 编码成 PNG 字节而不是交 BitmapSource：Poll 在后台线程，字节数组没有线程亲和性。
    /// </summary>
    static byte[] CreateArtwork(int track)
    {
        const int size = 96;
        var baseColor = CoverBase[track % CoverBase.Length];
        var accent = CoverAccent[track % CoverAccent.Length];
        var band = Lighten(baseColor, 0.35);
        var pixels = new byte[size * size * 4];
        for (int y = 0; y < size; y++)
        {
            for (int x = 0; x < size; x++)
            {
                // 斜带：x+y 落在中段的像素提亮，像专辑封面上的斜向高光。
                bool inBand = x + y >= size * 6 / 10 && x + y < size * 9 / 10;
                // 色块：右上角一小块强调色。
                bool inBlock = x >= size * 6 / 10 && y < size * 3 / 10;
                Color color = inBlock ? accent : inBand ? band : baseColor;
                int offset = (y * size + x) * 4;
                pixels[offset] = color.B;      // BGRA：BitmapSource.Create 按 Bgra32 读
                pixels[offset + 1] = color.G;
                pixels[offset + 2] = color.R;
                pixels[offset + 3] = 0xFF;
            }
        }

        var bitmap = BitmapSource.Create(size, size, 96, 96, PixelFormats.Bgra32, null,
            pixels, size * 4);
        // 冻结后跨线程只读；随后的 PNG 编码也不需要在 UI 线程。
        bitmap.Freeze();
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        using var stream = new MemoryStream();
        encoder.Save(stream);
        return stream.ToArray();
    }

    /// <summary>把颜色往白色提亮（0 = 原色，1 = 纯白）。</summary>
    static Color Lighten(Color color, double amount)
    {
        byte Mix(byte value) => (byte)Math.Round(value + (255 - value) * amount);
        return Color.FromRgb(Mix(color.R), Mix(color.G), Mix(color.B));
    }
}
