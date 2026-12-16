using System.Windows;
using Zeneon.Launcher.Backend;

namespace Zeneon.Launcher;

public partial class App : Application
{
    protected override void OnStartup(StartupEventArgs e)
    {
        AppPaths.EnsureDirectoriesExist();
        base.OnStartup(e);
    }
}
