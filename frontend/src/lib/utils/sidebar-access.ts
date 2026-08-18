import type { NavSubItem } from '$lib/components/SideBar/navData';

export type NavigationUser = {
	roles?: string[];
	is_superuser?: boolean;
	permissions?: Record<string, unknown>;
} | null;

type NavigationModelMap = Record<string, { name: string }>;

export function isNavigationItemVisible(
	item: NavSubItem,
	user: NavigationUser,
	modelMap: NavigationModelMap = {}
): boolean {
	if (item.exclude?.some((role) => user?.roles?.includes(role))) return false;
	if (item.authenticated) return Boolean(user);
	if (user?.is_superuser) return true;
	if (item.permissions) {
		return item.permissions.some((permission) =>
			Boolean(user?.permissions && Object.hasOwn(user.permissions, permission))
		);
	}

	const modelKey = item.href.split('/')[1];
	if (modelKey && Object.hasOwn(modelMap, modelKey)) {
		const model = modelMap[modelKey];
		return Boolean(user?.permissions && Object.hasOwn(user.permissions, `view_${model.name}`));
	}
	return false;
}
