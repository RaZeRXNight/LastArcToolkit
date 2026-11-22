<script lang="ts">
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import {
		AlertCircleIcon,
		CheckmarkCircle02Icon,
		Login01Icon,
		Logout01Icon,
		UserCircleIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { authState } from './client.svelte.js';

	let email = $state('');
	let password = $state('');
	let name = $state('');
	let localError = $state<string | null>(null);

	function resetFields() {
		localError = null;
		authState.error = null;
	}

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		localError = null;

		const cleanEmail = email.trim();
		if (!cleanEmail || !cleanEmail.includes('@')) {
			localError = 'Please enter a valid email address.';
			return;
		}
		if (password.length < 6) {
			localError = 'Password must be at least 6 characters long.';
			return;
		}

		try {
			if (authState.sheetMode === 'sign-up') {
				await authState.signUpEmail({
					email: cleanEmail,
					password,
					name: name.trim() || undefined
				});
			} else {
				await authState.signInEmail({
					email: cleanEmail,
					password
				});
			}
			password = '';
		} catch (err) {
			localError = err instanceof Error ? err.message : 'Authentication failed.';
		}
	}
</script>

<Sheet.Root
	bind:open={authState.sheetOpen}
	onOpenChange={(open) => {
		if (!open) resetFields();
	}}
>
	<Sheet.Content side="right" class="flex w-full flex-col gap-6 overflow-y-auto p-6 sm:max-w-md">
		<Sheet.Header>
			<Sheet.Title class="flex items-center gap-2 text-xl font-bold">
				<HugeiconsIcon icon={UserCircleIcon} strokeWidth={2} />
				<span>{authState.isAuthenticated ? 'Account & Session' : 'Last Arc Nexus Account'}</span>
			</Sheet.Title>
			<Sheet.Description>
				{#if authState.isAuthenticated}
					Signed in to Last Arc Nexus. Manage your campaigns, characters, and encounter states.
				{:else}
					Sign in or create an account to manage campaigns, party characters, and persistent
					encounters.
				{/if}
			</Sheet.Description>
		</Sheet.Header>

		<Separator />

		{#if authState.isAuthenticated && authState.user}
			{#if localError || authState.error}
				<Alert.Root variant="destructive">
					<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
					<Alert.Title>Authentication Error</Alert.Title>
					<Alert.Description>{localError ?? authState.error}</Alert.Description>
				</Alert.Root>
			{/if}

			<Card.Root>
				<Card.Header>
					<div class="flex items-center justify-between gap-2">
						<Card.Title class="text-base font-bold">{authState.user.name}</Card.Title>
						<Badge variant="secondary">
							<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} />
							<span>Active Session</span>
						</Badge>
					</div>
					<Card.Description>{authState.user.email}</Card.Description>
				</Card.Header>
				<Card.Content class="flex flex-col gap-2 text-xs text-muted-foreground">
					{#if authState.session?.expires_at}
						<div>
							Session expires: {new Date(authState.session.expires_at).toLocaleDateString()}
						</div>
					{/if}
				</Card.Content>
				<Card.Footer class="flex justify-end">
					<Button
						variant="destructive"
						size="sm"
						disabled={authState.loading}
						onclick={() => void authState.signOut().catch(() => {})}
					>
						{#if authState.loading}
							<Spinner data-icon="inline-start" />
						{:else}
							<HugeiconsIcon icon={Logout01Icon} strokeWidth={2} data-icon="inline-start" />
						{/if}
						<span>Sign Out</span>
					</Button>
				</Card.Footer>
			</Card.Root>
		{:else}
			<Tabs.Root
				value={authState.sheetMode}
				onValueChange={(val) => {
					if (val === 'sign-in' || val === 'sign-up') {
						authState.sheetMode = val;
						resetFields();
					}
				}}
			>
				<Tabs.List class="grid w-full grid-cols-2">
					<Tabs.Trigger value="sign-in">Sign In</Tabs.Trigger>
					<Tabs.Trigger value="sign-up">Create Account</Tabs.Trigger>
				</Tabs.List>

				<form onsubmit={handleSubmit} class="mt-4 flex flex-col gap-4">
					{#if localError || authState.error}
						<Alert.Root variant="destructive">
							<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
							<Alert.Title>Authentication Error</Alert.Title>
							<Alert.Description>{localError ?? authState.error}</Alert.Description>
						</Alert.Root>
					{/if}

					<Field.FieldGroup>
						{#if authState.sheetMode === 'sign-up'}
							<Field.Field>
								<Field.FieldLabel for="auth-name">Display Name</Field.FieldLabel>
								<Input
									id="auth-name"
									type="text"
									placeholder="Adventurer or GM name"
									autocomplete="name"
									bind:value={name}
								/>
							</Field.Field>
						{/if}

						<Field.Field>
							<Field.FieldLabel for="auth-email">Email Address</Field.FieldLabel>
							<Input
								id="auth-email"
								type="email"
								placeholder="gm@lastarc.realm"
								autocomplete="email"
								required
								bind:value={email}
							/>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="auth-password">Password</Field.FieldLabel>
							<Input
								id="auth-password"
								type="password"
								placeholder="At least 6 characters"
								autocomplete={authState.sheetMode === 'sign-up'
									? 'new-password'
									: 'current-password'}
								required
								bind:value={password}
							/>
							<Field.FieldDescription>
								{authState.sheetMode === 'sign-up'
									? 'Minimum 6 characters required.'
									: 'Enter your account password.'}
							</Field.FieldDescription>
						</Field.Field>
					</Field.FieldGroup>

					<Button type="submit" disabled={authState.loading} class="w-full">
						{#if authState.loading}
							<Spinner data-icon="inline-start" />
						{:else}
							<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
						{/if}
						<span>
							{authState.sheetMode === 'sign-up' ? 'Create Account & Sign In' : 'Sign In'}
						</span>
					</Button>
				</form>
			</Tabs.Root>
		{/if}
	</Sheet.Content>
</Sheet.Root>
