// Route table from the C1 card (section 9 of the card). One entry per screen;
// paths are frozen contract, screen names must end in "Screen".
import { lazy, type ComponentType } from "react";
import { createBrowserRouter, type RouteObject } from "react-router";
import Layout from "./components/Layout";

export const screenRoutes = [
  { path: "/", screen: "HomeScreen" },
  { path: "/login", screen: "LoginScreen" },
  { path: "/signup", screen: "SignupScreen" },
  { path: "/plants/new", screen: "PlantSetupScreen" },
  { path: "/plants/:plantId", screen: "PlantDetailScreen" },
  { path: "/plants/:plantId/diagnoses", screen: "DiagnosisHistoryScreen" },
  { path: "/plants/:plantId/history", screen: "HistoryScreen" },
  { path: "/devices/add", screen: "AddDeviceScreen" },
  { path: "/devices", screen: "DevicesScreen" },
  { path: "/account", screen: "AccountScreen" },
  { path: "/help", screen: "HelpScreen" },
] as const;

type ScreenName = (typeof screenRoutes)[number]["screen"];

const screens: Record<ScreenName, ComponentType> = {
  HomeScreen: lazy(() => import("./screens/home/HomeScreen")),
  LoginScreen: lazy(() => import("./screens/auth/LoginScreen")),
  SignupScreen: lazy(() => import("./screens/auth/SignupScreen")),
  PlantSetupScreen: lazy(() => import("./screens/plant-setup/PlantSetupScreen")),
  PlantDetailScreen: lazy(() => import("./screens/plant-detail/PlantDetailScreen")),
  DiagnosisHistoryScreen: lazy(() => import("./screens/diagnosis-history/DiagnosisHistoryScreen")),
  HistoryScreen: lazy(() => import("./screens/history/HistoryScreen")),
  AddDeviceScreen: lazy(() => import("./screens/add-device/AddDeviceScreen")),
  DevicesScreen: lazy(() => import("./screens/devices/DevicesScreen")),
  AccountScreen: lazy(() => import("./screens/account/AccountScreen")),
  HelpScreen: lazy(() => import("./screens/help/HelpScreen")),
};

export function createAppRouter() {
  const children: RouteObject[] = screenRoutes.map(({ path, screen }) => {
    const Screen = screens[screen];
    return { path, element: <Screen /> };
  });
  return createBrowserRouter([{ element: <Layout />, children }]);
}
