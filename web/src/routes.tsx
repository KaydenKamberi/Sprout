// Route table from the C1 card (section 9 of the card). One entry per screen;
// paths are frozen contract, screen names must end in "Screen".
import { lazy, type ComponentType } from "react";
import { createBrowserRouter, type RouteObject } from "react-router";
import Layout from "./components/Layout";

export const screenRoutes = [
  { path: "/", screen: "HomeScreen", folder: "home/HomeScreen" },
  { path: "/login", screen: "LoginScreen", folder: "auth/LoginScreen" },
  { path: "/signup", screen: "SignupScreen", folder: "auth/SignupScreen" },
  { path: "/plants/new", screen: "NewPlantScreen", folder: "plant-setup/NewPlantScreen" },
  { path: "/plants/:plantId", screen: "PlantDetailScreen", folder: "plant-detail/PlantDetailScreen" },
  { path: "/plants/:plantId/diagnoses", screen: "DiagnosesScreen", folder: "diagnosis-history/DiagnosesScreen" },
  { path: "/plants/:plantId/history", screen: "HistoryScreen", folder: "history/HistoryScreen" },
  { path: "/devices/add", screen: "AddDeviceScreen", folder: "add-device/AddDeviceScreen" },
  { path: "/devices", screen: "DevicesScreen", folder: "devices/DevicesScreen" },
  { path: "/account", screen: "AccountScreen", folder: "account/AccountScreen" },
  { path: "/help", screen: "HelpScreen", folder: "help/HelpScreen" },
] as const;

type ScreenName = (typeof screenRoutes)[number]["screen"];

const screens: Record<ScreenName, ComponentType> = {
  HomeScreen: lazy(() => import("./screens/home/HomeScreen")),
  LoginScreen: lazy(() => import("./screens/auth/LoginScreen")),
  SignupScreen: lazy(() => import("./screens/auth/SignupScreen")),
  NewPlantScreen: lazy(() => import("./screens/plant-setup/NewPlantScreen")),
  PlantDetailScreen: lazy(() => import("./screens/plant-detail/PlantDetailScreen")),
  DiagnosesScreen: lazy(() => import("./screens/diagnosis-history/DiagnosesScreen")),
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
