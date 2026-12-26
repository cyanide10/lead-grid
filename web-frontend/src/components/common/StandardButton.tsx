import { Button } from '@chakra-ui/react';
import { DESIGN_CONSTANTS } from '@/config/design.constants';
import type { ReactNode, ComponentProps } from 'react';

const { PRIMARY, SECONDARY, DANGER } = DESIGN_CONSTANTS.BUTTON;

const VARIANT_STYLES = {
  primary: {
    bg: PRIMARY.BG,
    color: PRIMARY.COLOR,
    _hover: PRIMARY.HOVER,
    fontWeight: 'bold',
  },
  secondary: {
    bg: SECONDARY.BG,
    color: SECONDARY.COLOR,
    border: SECONDARY.BORDER,
    borderColor: SECONDARY.BORDER_COLOR,
    _hover: SECONDARY.HOVER,
  },
  outline: {
    variant: 'outline',
    borderColor: 'gray.300',
    color: 'gray.700',
    _hover: {
      bg: 'gray.50',
      borderColor: 'gray.400',
    },
  },
  ghost: {
    variant: 'ghost',
    color: 'gray.700',
    _hover: {
      bg: 'gray.100',
    },
  },
  danger: {
    bg: DANGER.BG,
    color: DANGER.COLOR,
    _hover: {
      bg: DANGER.HOVER.BG || 'red.600',
      transform: DANGER.HOVER.TRANSFORM,
      boxShadow: DANGER.HOVER.SHADOW,
    },
    fontWeight: 'bold',
  },
} as const;

interface StandardButtonProps extends Omit<ComponentProps<typeof Button>, 'variant'> {
  variant?: keyof typeof VARIANT_STYLES;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

export const StandardButton = ({
  variant = 'primary',
  leftIcon,
  rightIcon,
  children,
  ...props
}: StandardButtonProps) => (
  <Button {...VARIANT_STYLES[variant]} transition="all 0.2s" {...props}>
    {leftIcon}
    {children}
    {rightIcon}
  </Button>
);

export default StandardButton;
