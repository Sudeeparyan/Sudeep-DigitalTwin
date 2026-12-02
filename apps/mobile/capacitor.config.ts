/**
 * Capacitor 7 mobile wrapper configuration for Sudeep's Digital World (SDT-MOB-003).
 * Consumes the built static bundle from `apps/world/dist` (already gated by `scripts/privacy-scan.mjs`).
 */
export interface CapacitorMobileConfig {
  readonly appId: string;
  readonly appName: string;
  readonly webDir: string;
  readonly backgroundColor: string;
  readonly server: {
    readonly androidScheme: "https";
    readonly iosScheme: "capacitor";
    readonly hostname: string;
    readonly allowNavigation: readonly string[];
  };
  readonly android: {
    readonly allowMixedContent: boolean;
    readonly captureInput: boolean;
    readonly webContentsDebuggingEnabled: boolean;
  };
  readonly ios: {
    readonly contentInset: "always" | "automatic" | "never";
    readonly limitsNavigationsToAppBoundDomains: boolean;
    readonly preferredContentMode: "mobile" | "desktop";
  };
  readonly plugins: {
    readonly StatusBar: {
      readonly overlaysWebView: boolean;
      readonly style: "DARK" | "LIGHT";
      readonly backgroundColor: string;
    };
    readonly SplashScreen: {
      readonly launchShowDuration: number;
      readonly launchAutoHide: boolean;
      readonly backgroundColor: string;
      readonly androidSplashResourceName: string;
      readonly showSpinner: boolean;
    };
    readonly Haptics: {
      readonly enabled: boolean;
    };
    readonly Keyboard: {
      readonly resize: "body" | "ionic" | "native" | "none";
      readonly style: "DARK" | "LIGHT";
    };
    readonly LocalNotifications: {
      readonly smallIcon: string;
      readonly iconColor: string;
      readonly lockScreenRedacted: boolean;
    };
    readonly Passkeys: {
      readonly rpId: string;
      readonly associatedDomains: readonly string[];
      readonly androidAssetLinksPath: string;
      readonly appleAppSiteAssociationPath: string;
      readonly userVerification: "required";
    };
  };
}

const config: CapacitorMobileConfig = {
  appId: "dev.sudeeparyan.digitaltwin",
  appName: "Sudeep Digital World",
  webDir: "../world/dist",
  backgroundColor: "#080d1a",
  server: {
    androidScheme: "https",
    iosScheme: "capacitor",
    hostname: "sudeeparyan.github.io",
    allowNavigation: ["sudeeparyan.github.io", "localhost", "127.0.0.1"],
  },
  android: {
    allowMixedContent: false,
    captureInput: true,
    webContentsDebuggingEnabled: false,
  },
  ios: {
    contentInset: "always",
    limitsNavigationsToAppBoundDomains: true,
    preferredContentMode: "mobile",
  },
  plugins: {
    StatusBar: {
      overlaysWebView: true,
      style: "DARK",
      backgroundColor: "#080d1a",
    },
    SplashScreen: {
      launchShowDuration: 600,
      launchAutoHide: true,
      backgroundColor: "#080d1a",
      androidSplashResourceName: "splash",
      showSpinner: false,
    },
    Haptics: {
      enabled: true,
    },
    Keyboard: {
      resize: "body",
      style: "DARK",
    },
    LocalNotifications: {
      smallIcon: "ic_stat_nexus",
      iconColor: "#67e8f9",
      lockScreenRedacted: true,
    },
    Passkeys: {
      rpId: "sudeeparyan.github.io",
      associatedDomains: ["webcredentials:sudeeparyan.github.io", "applinks:sudeeparyan.github.io"],
      androidAssetLinksPath: "/.well-known/assetlinks.json",
      appleAppSiteAssociationPath: "/.well-known/apple-app-site-association",
      userVerification: "required",
    },
  },
};

export default config;
